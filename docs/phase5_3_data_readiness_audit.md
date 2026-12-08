# Phase 5.3 — independent annotation data readiness

Date: 2026-11-09. Verdict: **prepared_awaiting_annotation**. No authorized eligible real report cohort or independent human roster is established by this repository. Independent human annotations completed: **0**; actual human adjudications: **0**; agreement statistics: **unavailable, not calculated**. Fictional infrastructure submissions used in tests are not human work or NLP benchmark gold.

## Actual local sources, minimum metadata only

The scoped audit inventories project data/artifacts and inspects CSV headers/counts/hashes, plus explicitly synthetic Phase 3 provenance. It does not print report cells, patient identifiers, source excerpts or annotation comments. It does not scan unrelated user folders. Runtime/vendor files and disposable test outputs are not candidate clinical corpora. No external data is downloaded.

| Existing source | Metadata rows | Nonempty report cells | Eligibility |
|---|---:|---:|---|
| data/raw/ptb-xl/ptbxl_database.csv, current 1.0.3 | 21,799 | 21,797 | Not established for independent annotation |
| data/raw/ptb-xl-phase25/ptbxl_database.csv | 21,799 | 21,797 | Exact metadata-file duplicate of the current source, not additional reports |
| artifacts/ptbxl_exp0_runtime/phase24_metadata/ptbxl_database.csv, historical 1.0.1 | 21,837 | 21,835 | Historical release with overlap, not additional independent eligible reports |

These tables contain patient-identifier columns and potentially sensitive clinical narrative. Their presence is not permission for annotation or proof of English-language suitability/de-identification. Aggregate report-cell counts are availability inventory, not unique patient/report counts for a new benchmark. Current duplicate SHA-256 is `7600de9c1b27d181d850b3c6038a35d7c3ddb6bb33b702e3a20252a6859d216b`; historical metadata SHA-256 is `cd9bf4e6445c5e022605857c4d6f90c90ff0e62df847da52efaebe94de786156`. No cells/IDs are copied into new templates, public fixtures or docs. No report/ECG pairing is invented.

Phase 3.1's 60 synthetic development reports, Phase 3.2's 80/93 development reports/claims and Phase 3.3's 72/104 internal prediction-blinded challenge remain historical internal material. Phase 4 fixtures/CLI examples are fictional derivatives. Their source/annotation independence cannot be established by relabeling them. No independent human annotator/adjudicator record or separately authorized collection manifest was found in the scoped project sources. Absence here does not claim no people/reports exist outside the repository.

## Prepared infrastructure

The [annotation protocol](phase5_3_annotation_protocol.md), [annotator guidelines](phase5_3_annotator_guidelines.md), [adjudication workflow](phase5_3_adjudication_protocol.md), distinct [versioned package schema](../artifacts/phase53/annotation_package.schema.json), three blank role templates and new validation/export/submission CLI prepare future collection. See [readiness JSON](../artifacts/phase53/annotation_readiness.json), [schema checks](../artifacts/phase53/schema_validation_results.json), [fictional fixture results](../artifacts/phase53/synthetic_fixture_results.json) and [final closure](../artifacts/phase53/phase53_summary.json) for actual counts/hashes/tests/file inventory. No blank template claims a human identity, submitted label or completed annotation.

Protocol/schema/guidelines are frozen before any future human annotation. Cohort/roster/source hashes and a study timestamp must also be frozen. A/B exports contain no predictions or peer labels; adjudicator access requires both complete initial cohorts. Submitted files use exclusive content-addressed writes with duplicate/hash/source/reference checks. Generic CLI errors do not echo Pydantic inputs or sensitive text. Local access-control/independence declarations are evidence requirements, not authenticated guarantees.

## External prerequisites remain unresolved

An authorized coordinator must establish research permission, consent/legal/institutional requirements, privacy review/de-identification, language/cohort eligibility, grouping/related-template policy, secure retention and independently qualified A/B/adjudicator availability. Use trusted patient grouping only when approved pseudonymous identifiers/provenance actually exist. Configure restrictive NTFS permissions and separate annotator workspaces; an ignored Git directory is not access control. Freeze actual identity/independence/blinding evidence and final adjudicated gold before any future parser evaluation. Do not reuse exposed challenge reports as new independent evaluation material.

The writer permits project .tmp/ for fictional tests and data/raw/private-annotations/ for a separately approved private study; existing data/raw Git exclusion is preserved. Real-source access/export/submission is blocked without required authorization/privacy/access-control attestations. No ACL or private corpus is created by this phase. No agreement/performance statistic is computed; richer probable/unknown/ambiguous and duration categories remain distinct from parser enums. Historical parser/gold/results, Phase 5.1 protocol and Phase 5.2 implementations/results are preserved. Stop before Phase 5.4.

## Package layout and lifecycle

An authorized coordinator prepares the exact versioned study_manifest.json and sources.json described by the package schema. The manifest binds study/source hashes, the full ordered report set, three distinct assigned pseudonyms, language eligibility, protocol/guideline/adjudication/schema hashes, aware freeze time and required authorization/privacy/access-control references. Neither corpus nor roster is supplied automatically from PTB-XL. Current public templates remain unassigned drafts; no private study is initialized by this phase.

```text
data/raw/private-annotations/<approved-pseudonymous-study>/
    study_manifest.json
    sources.json
    submissions/<canonical-file-sha256>.json  # exclusively created by submit
```

Use separate sibling A/B/adjudicator workspaces, not children of the collector. `export` includes the assigned source set, blank bound drafts and all four frozen instruction/schema files. Initial workspaces contain no original peer submissions or predictions. Adjudicator export additionally copies both original submitted file sets byte-for-byte, and only after both complete initial cohorts exist. `submit` validates a completed record and adds a new content-addressed file under an exclusive package lock; it never edits a prior record. `validate` checks the complete package and its role/cohort/source/adjudication context. Package state can be awaiting_initial_annotations, ready_for_adjudication, adjudication_in_progress or adjudicated; that is workflow state, not clinical acceptance.

The CLI validates standalone draft templates structurally and checks their protocol binding. It explicitly reports source_offsets_checked=false for an unbound draft, rather than implying a source-backed annotation. Full source-offset validation requires the approved/fictional package and matching report text. Clinical access is gated before opening sources.json. Submitted files must use the tool's canonical UTF-8 JSON encoding/content-addressed naming. A changed store file, malformed input, concurrent write, duplicate role/report or source mismatch is rejected with a fixed code and no sensitive input dump.

The synthetic timestamps/IDs/labels are deterministic lifecycle/schema test values, not observations of human work. **38 fictional cases, three draft-template checks and 78 focused tests pass (44.86 s)**. The full suite passes **1,185 tests (1,107 historical + 78 new), zero failures/skips, five existing WFDB/pandas warnings in 199.67 s**. Four audit products repeat byte-identically. Preservation: **392/394 captured pre-existing files unchanged**, only current status and Phase 5 handover updated; all captured parser/gold/results/protocols/Phase 5.2 code/artifacts/model assets/recordings, 42 Phase 1 distribution metadata files and 27 legacy package versions preserved. Scope does not byte-hash every runtime binary. Executed [focused XML](../artifacts/phase53/focused_tests.xml)/[full XML](../artifacts/phase53/full_tests.xml) evidence and final source/product hashes are retained in the closure summary. Original replay guards confirm no model weights loaded/forward execution. No agreement is calculated from these cases. Protocol SHA-256: `55a3059c89813171614fe4032c13e31c068f2fec2381e817f7bcedce3aaf3059`. Schema SHA-256: `4bba843951e0db3e031eafe5d018fad3e68e3082289472f5db8a32a6562a962b`. The freeze record also pins guideline/adjudication hashes and the before-change history-manifest hash.

## Exact Windows PowerShell reproduction

All infrastructure work/checks were performed by the agent. The user needs no installation, dataset download or manual annotation to close Phase 5.3. Repeat in the existing isolated environment:

```powershell
Set-Location 'C:\Users\dakshant\Desktop\CardioGuard'
$env:TEMP = (Join-Path $PWD '.tmp')
$env:TMP = $env:TEMP
$env:MPLCONFIGDIR = (Join-Path $PWD '.runtime\exp0\matplotlib')
.\.venv\Scripts\python.exe scripts\manage_annotations.py validate-template --file artifacts\phase53\templates\annotator_a.template.json
.\.venv\Scripts\python.exe scripts\manage_annotations.py validate-template --file artifacts\phase53\templates\annotator_b.template.json
.\.venv\Scripts\python.exe scripts\manage_annotations.py validate-template --file artifacts\phase53\templates\adjudicator.template.json

$repeatDir = Join-Path '.tmp' ('phase53-repeat-' + [guid]::NewGuid().ToString('N'))
.\.venv\Scripts\python.exe scripts\audit_annotation_readiness.py --output-dir $repeatDir
if ($LASTEXITCODE -ne 0) { throw 'Annotation infrastructure replay failed' }
foreach ($name in @('annotation_readiness.json', 'schema_validation_results.json', 'synthetic_annotation_fixtures.json', 'synthetic_fixture_results.json')) {
    if ((Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $repeatDir $name)).Hash -ne (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path 'artifacts\phase53' $name)).Hash) {
        throw "Replay differs: $name"
    }
}
.\.venv\Scripts\python.exe -m pytest -q tests\test_annotation_workflow.py -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase53-focused-tests --junitxml=.tmp\phase53-focused.xml
.\.venv\Scripts\python.exe -m pytest -q -p scripts.phase25_test_cache -p test_support.phase31 -p test_support.phase32 --basetemp=.tmp\phase53-full-tests --junitxml=.tmp\phase53-full.xml
```

The new schema/templates/protocol freeze were initialized once using `scripts\audit_annotation_readiness.py --initialize`; that option now rejects an already frozen protocol. Subsequent audits use a fresh temporary output directory and compare the four generated outputs. Do not reinitialize or overwrite a frozen protocol to improve results.

Future separately authorized collection uses these CLI forms after the coordinator prepares an approved local package and independent roster; they are documentation, not commands executed on real data in this phase:

```powershell
.\.venv\Scripts\python.exe scripts\manage_annotations.py validate --package-dir $approvedCollector
.\.venv\Scripts\python.exe scripts\manage_annotations.py export --package-dir $approvedCollector --role annotator_a --output-dir $newPrivateAWorkspace
.\.venv\Scripts\python.exe scripts\manage_annotations.py export --package-dir $approvedCollector --role annotator_b --output-dir $newPrivateBWorkspace
.\.venv\Scripts\python.exe scripts\manage_annotations.py submit --package-dir $approvedCollector --file $completedIndependentRecord
.\.venv\Scripts\python.exe scripts\manage_annotations.py export --package-dir $approvedCollector --role adjudicator --output-dir $newPrivateAdjudicatorWorkspace
```

These variables must refer to approved local paths and genuine human submissions, not current blank templates or historical synthetic gold. The final command is blocked until both entire initial cohorts are submitted. Validation is integrity/safeguard enforcement, not proof of actual authorship, authorization truth, correct language interpretation or clinical validity. Stop after Phase 5.3.
