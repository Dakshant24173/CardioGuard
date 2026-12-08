# Phase 6.1 — Intended browser workflow

Date: 2026-11-09. **Design only.** No website, upload handler or session adapter has been implemented. All future visible results are research-engineering observations; clinical comparisons remain ineligible.

| Step | Intended user experience | Existing backend / remaining application work |
|---|---|---|
| 1. Open | See CardioGuard overview, prototype limitation and Start review | Browser shell/navigation pending; no server is running |
| 2. Select ECG | Eventually upload a digital 12-lead recording; initially select explicit saved evidence or a fictional demo | Generic upload unavailable. WFDB `.hea` + `.dat` pair is the proposed first digital format, conditional on a safe reader/worker/provenance bridge. No image/PDF/CSV/EDF/DICOM parser is verified |
| 3. Supply interpretation | Paste original AI-generated report, or optionally choose UTF-8 `.txt`; choose one input mode | Existing `parse_report` and CLI UTF-8 decoder verified. Browser bytes adapter pending; no OCR/PDF/DOCX parser exists. Structured ReportClaims JSON is an optional advanced mode requiring its existing validator |
| 4. Validate | Get precise format, missing-file, unit/lead/shape or report-schema messages | Existing numerical/contract validators can be reused, but safe upload/path/content/size validation is still needed. Decoding/contract success is not clinical quality |
| 5. Prepare sources | Parse once, review literal claims, confirm the intended report/evidence pairing | Parser 1.2 proposed explicitly; source bytes/text offsets unchanged. Pairing adapter must create an explicit caller declaration after confirmation, with exact canonical hashes. No inferred patient/episode match |
| 6. Process | See the operation actually executing; distinguish unavailable ECG processing from review processing | Legacy ECG runner only supports audited local PTB-XL records. Modern pipeline consumes evidence, does not run ECG inference. Proposed worker stays disabled until its gaps are resolved |
| 7. Integrate/compare | Existing pipeline validates report/evidence/association and produces abstaining observations | `run_pipeline` verified for structured/raw modes; recommended app uses structured parsed report. `validate_pipeline_sources` needs the complete original request |
| 8. Explain | See engineering attention and source-bound review explanations | `explain_sources` + `audit_review_sources` verified; app orchestration/rendering pending. Score and polarity never decide medical truth |
| 9. Inspect | Open a claim to see exact quotation, labels, original evidence score/null, references and every blocker | Existing ReviewBundle fields and pointer validation support this; display must preserve source ordering/repetitions and unavailable/unsupported states |
| 10. Reset or fail | Clear the session; if anything fails, see the actual stage/reason and remaining limitations | Session cleanup/controller pending. No completed badge or prior result may survive failed/edited inputs; external errors remain separately labeled application events |

## Paired-input freeze

Two uploads in one browser session do not prove a report/ECG association. The planned confirmation identifies only the caller-selected pair. The declaration uses `origin=caller_asserted` for genuine user selections, `synthetic_example` only for genuinely fictional examples; explicit report/evidence/ECG IDs and source references/hashes; and unavailable patient/acquisition relationship fields when no verified source exists. Do not derive identifiers from names, report text, directories or dates. A confirmation is never labeled authenticated.

The exact parsed dictionary is frozen before its association hash is computed. Use the structured pipeline path afterward. Editing report text, source evidence or parser version clears prior pairing, sources, outputs and explanations and requires another explicit confirmation. An application analysis ID may change while the deterministic backend run ID for identical inputs stays the same; neither is a patient identifier.

## Failure and absence paths

- No ECG/upload bridge: explain that new-waveform processing is unavailable; allow separately selected saved-evidence review only when labeled and explicitly paired. Never substitute a demo score for the upload.
- Malformed report/evidence or stale association: retain the rejected source event and blocked attention; never replace with empty claims, zero scores or an automatic repair.
- Valid unavailable evidence: existing contracts can carry null scores and explicit output-unavailable reasons. Mechanically completed review still abstains. A missing evidence object is a pipeline rejection, not equivalent to a valid unavailable-evidence record.
- Unknown/possible/historical/unsupported claim: preserve those labels and source offsets; show inherited manual-review reasons. Unsupported mapping is distinct from an approved vocabulary target whose score is null.
- Backend failure: show its `rejected` or `execution_error` run and exact stage statuses. Trusted intermediate restrictions remain explicitly intermediate; no final claim/score/comparison is published.
- Explanation audit failure: suppress unaudited interpretation; show a blocked audit event. Application I/O/cancellation failures need their own event envelope and cannot be presented as a validated final PipelineRun.
- Zero extracted claims: say “No supplied claims were available for this review”; omission coverage remains unassessed. Never display “normal ECG” or “no abnormality.”

## Acceptance scenarios for a future implementation

Verify one completed-abstaining saved-evidence review, explicit unavailable evidence, invalid association, unknown/historical/unsupported language, empty claims, failed backend stage and rejected explanation audit. Also verify two isolated sessions, edits invalidating old results, repeated UI reruns without duplicate submission, UTF-8/CRLF/Unicode span preservation, malicious filenames/header references, no private logs and cleanup after reset/error/crash recovery. These are proposed application acceptance tests, not tests executed against an application in Phase 6.1.

See [architecture](phase6_1_application_architecture.md), [source interface map](phase6_1_backend_integration_map.md) and [display specification](phase6_1_ui_specification.md). Stop before Phase 6.2 implementation.
