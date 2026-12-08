"""Local CardioGuard review website. Every published review passes backend source audits."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import streamlit as st

from cardioguard_app.application_events import ApplicationFailure
from cardioguard_app.demo_loader import SelectedSource, SourceOption, load_source, source_options
from cardioguard_app import session_controller as controller
from cardioguard_app import ecg_upload as upload_api


DISCLAIMER = "Research prototype. Engineering review observations only; not a clinical diagnosis or a clinically validated decision-support system."
SECTIONS = ("Overview", "ECG & report", "Processing", "Results", "Limitations & audit")


def audit_status_label(source_state):
    """Describe the audit result without presenting an audited failure as success."""
    return {
        "validated": "Validated",
        "pipeline_failed": "Failure audited",
    }.get(source_state, "Unavailable")


def initialize():
    defaults = dict(draft_report="", draft_kind="fictional", draft_selection="demo-rhythm", draft_schema="1.2", section="Overview")
    for name, value in defaults.items():
        if name not in st.session_state:
            st.session_state[name] = value
    if "review_session" not in st.session_state:
        st.session_state.review_session = controller.ReviewSession()
    if "ecg_upload" not in st.session_state:
        st.session_state.ecg_upload = upload_api.ECGUpload()
    if "_next_section" in st.session_state:
        st.session_state.section = st.session_state.pop("_next_section")
    controller.synchronize(st.session_state.review_session, st.session_state.draft_report,
        st.session_state.draft_selection, st.session_state.draft_schema)


def change_input():
    st.session_state.draft_report = st.session_state._report_widget
    invalidate()


def invalidate():
    controller.synchronize(st.session_state.review_session, st.session_state.draft_report,
        st.session_state.draft_selection, st.session_state.draft_schema)
    st.session_state._pairing_checkbox = False


def change_source():
    st.session_state.draft_selection = st.session_state._source_choice
    st.session_state.draft_report = ""
    st.session_state._report_widget = ""
    invalidate()


def change_kind():
    st.session_state.draft_kind = st.session_state._source_kind
    st.session_state.ecg_upload = upload_api.ECGUpload()
    st.session_state.upload_generation = st.session_state.get("upload_generation", 0) + 1
    st.session_state._ecg_confirm = False
    choices = source_options(st.session_state.draft_kind)
    st.session_state.draft_selection = "upload:pending" if st.session_state.draft_kind == "upload" else choices[0].selection_id if choices else "unavailable"
    st.session_state._source_choice = st.session_state.draft_selection
    st.session_state.draft_report = ""
    st.session_state._report_widget = ""
    invalidate()


def change_schema():
    st.session_state.draft_schema = st.session_state._parser_choice
    invalidate()


def load_fictional_report():
    try:
        selected = load_source(st.session_state.draft_selection)
        if selected.option.kind == "fictional":
            st.session_state.draft_report = selected.suggested_report
            st.session_state._report_widget = selected.suggested_report
            invalidate()
    except ApplicationFailure as failure:
        session = st.session_state.review_session
        session.publication = session.prepared = session.confirmation = None
        session.application_event = failure.event.to_dict()
        session.state = "blocked"


def confirm():
    controller.confirm_pairing(st.session_state.review_session, st.session_state._pairing_checkbox)


def clear_session():
    # Clears durable and widget references in this Streamlit session only.
    for key in list(st.session_state):
        del st.session_state[key]


def open_review():
    st.session_state.section = "ECG & report"


def change_uploaded_file(key, role):
    upload = st.session_state.ecg_upload
    incoming = st.session_state.get(key)
    name, data = "", b""
    oversized = False
    if incoming is not None:
        limit = upload_api.SIGNAL_BYTES if role == "signal" else upload_api.HEADER_LIMIT
        oversized = incoming.size > limit
        name = incoming.name
        data = incoming.getvalue() if not oversized else b""
    if role == "header":
        changed = upload_api.select_upload(upload, name, data, upload.signal_name, upload.signal_bytes)
    else:
        changed = upload_api.select_upload(upload, upload.header_name, upload.header_bytes, name, data)
    if changed or oversized:
        st.session_state.draft_selection = "upload:pending:" + (upload.fingerprint or "")
        st.session_state.draft_report = ""
        st.session_state._report_widget = ""
        st.session_state._ecg_confirm = False
        invalidate()
    if oversized:
        upload.status, upload.error_code = "upload_rejected", "oversized_upload"


def confirm_uploaded_ecg():
    upload_api.confirm_ecg(st.session_state.ecg_upload, st.session_state._ecg_confirm)


def upload_section(session):
    upload = st.session_state.ecg_upload
    st.subheader("Upload an original verified PTB-XL recording")
    st.write("This controlled path accepts original 100 Hz WFDB .hea/.dat pairs from the ten reconciled validation records. Generic ECGs, arrays, PDFs and images are unsupported. The original runner and evidence contract require real PTB-XL metadata; no metadata is invented.")
    st.caption("1000 samples × 12 leads · 100 Hz · 10 seconds · mV · I, II, III, aVR, aVL, aVF, V1–V6. Header labels AVR/AVL/AVF are preserved exactly; signals are never reordered or resampled.")
    generation = st.session_state.get("upload_generation", 0)
    for role, label, extension in [("header", "WFDB header (.hea)", "hea"), ("signal", "WFDB signal (.dat)", "dat")]:
        key = "_ecg_" + role + "_" + str(generation)
        st.file_uploader(label, type=[extension], max_upload_size=1, key=key,
            on_change=change_uploaded_file, args=(key, role))
    st.caption("Header limit: 4 KiB. Signal: exactly 24,000 bytes, WFDB format 16. File content and published historical hashes are checked; extensions alone are insufficient.")
    st.write("**ECG stage:** " + upload.status.replace("_", " "))
    if upload.error_code:
        st.warning("The uploaded ECG cannot advance: " + upload.error_code.replace("_", " ") + ". No stale evidence or review result is published.")
    if st.button("Validate uploaded ECG", key="validate_upload", disabled=not upload.header_bytes or not upload.signal_bytes or upload.attempted):
        session.publication = session.prepared = session.confirmation = None
        with st.spinner("Validating uploaded bytes and decoding the ECG in the isolated runtime…"):
            upload_api.inspect_upload(upload)
        st.session_state._ecg_confirm = False
        st.rerun()
    if upload.validation is not None:
        import pandas as pd
        st.caption("Physical waveform preview · input-format validation only; clinical signal quality is unassessed")
        preview = pd.DataFrame(upload.validation["preview"], columns=upload_api.LEADS)
        preview.index = pd.Index([sample / 100 for sample in range(1000)], name="Time (seconds)")
        st.line_chart(preview, height=220)
        info = upload.validation["input"]
        st.write("Validated: **1000 × 12**, **100 Hz**, **10 seconds**, all **mV**; zero missing/non-finite values.")
        with st.expander("ECG source identity, exact metadata and hashes"):
            st.json(dict(input=info, source=upload.validation["source"], inspection_worker=upload.validation["worker_sha256"]))
        if not upload.attempted:
            st.checkbox("I confirm this exact checksum-matched ECG and its displayed metadata for fresh engineering inference.",
                key="_ecg_confirm", on_change=confirm_uploaded_ecg)
            if st.button("Run fresh inference", type="primary", key="run_fresh_inference", disabled=upload.confirmation is None):
                session.publication = session.prepared = session.confirmation = None
                with st.spinner("Running the original exp0 model in isolated Python 3.7.4…"):
                    upload_api.infer_upload(upload)
                if upload.inference is not None:
                    st.session_state.draft_selection = "upload:" + upload.inference["receipt"]["evidence_sha256"]
                    invalidate()
                st.rerun()
    if upload.inference is None:
        return None
    st.info("Fresh inference completed and ECG Evidence 1.0 validated. Enter a report below, then separately confirm the report/ECG pairing. This establishes no clinical correctness.")
    result = upload.inference
    with st.expander("Fresh inference provenance"):
        st.json(result["receipt"])
    return SelectedSource(SourceOption(st.session_state.draft_selection, "Uploaded checksum-matched ECG · fresh inference", "upload"),
        result["evidence"], None, "session://" + result["request"]["job_id"] + "/evidence", [], "local-engineering-review-only")


def style():
    # Static presentation only. Source text is rendered with st.text, never interpolated into HTML.
    st.html("""<style>
    .stMainBlockContainer {max-width:1160px;padding-top:4.5rem;padding-bottom:3rem;}
    h1,h2,h3 {letter-spacing:-.035em;}
    h1 {font-size:2.8rem!important;font-weight:700!important;}
    [data-testid="stSidebar"] {border-right:1px solid #e2e9ef;}
    [data-testid="stMetric"] {background:white;border:1px solid #e2e9ef;border-radius:14px;padding:18px;}
    [data-testid="stMetricValue"] {font-size:1.5rem;}
    .cg-eyebrow {font-size:.75rem;letter-spacing:.16em;font-weight:700;color:#087f8c;text-transform:uppercase;}
    .cg-brand {display:flex;align-items:center;gap:10px;font-size:1.35rem;font-weight:750;margin-bottom:5px;}
    .cg-mark {color:#087f8c;font-size:1.7rem;}
    .cg-intro {font-size:1.15rem;color:#536879;max-width:760px;line-height:1.7;}
    .cg-note {font-size:.85rem;color:#647a8a;line-height:1.6;}
    .stButton button:focus-visible, input:focus-visible, textarea:focus-visible, [role="radio"]:focus-visible {outline:3px solid #087f8c!important;outline-offset:3px!important;}
    h1,h2,h3 {line-height:1.22;}
    @media(max-width:640px){h1 {font-size:2rem!important;}.stMainBlockContainer{padding-top:4.5rem;}}
    @media(prefers-reduced-motion:reduce){*,*::before,*::after{scroll-behavior:auto!important;transition-duration:.01ms!important;}}
    </style>""")


def overview():
    st.html('<div class="cg-eyebrow">CardioGuard · Local research workspace</div>')
    st.title("A clearer view of every claim.")
    st.html('<p class="cg-intro">Bring an AI-generated interpretation into a structured review. Inspect its original wording, available evidence, and the reasons a clinical comparison remains unresolved.</p>')
    st.button("Start review →", type="primary", on_click=open_review, key="start_review")
    st.write("")
    columns = st.columns(3)
    for column, number, title, text in zip(columns, ("01", "02", "03"),
            ("Choose a source", "Confirm the pairing", "Inspect the review"),
            ("Select a verified saved-score example or an explicitly fictional demonstration.",
             "Preserve the report wording and explicitly select the evidence you want to review alongside it.",
             "Read claim-level observations, missing evidence and every unresolved blocker.")):
        with column.container(border=True):
            st.caption(number)
            st.subheader(title)
            st.write(text)
    with st.container(border=True):
        st.subheader("Three clearly labeled modes")
        st.write("**Saved-evidence review** uses one allowlisted existing numerical research output. It provides no corresponding clinical report; you must supply and confirm the report pairing.")
        st.write("**Fictional demonstration** reuses existing synthetic engineering fixtures. Its scores and relationships are fictional and establish no clinical performance.")
        st.write("**Controlled ECG upload** validates an original checksum-matched PTB-XL WFDB pair, previews the signal and runs fresh inference only after source confirmation. Generic ECG uploads remain unsupported.")


def show_event(session):
    if session.application_event:
        st.warning(session.application_event["message"])
        st.caption("Application event · " + session.application_event["code"])


def input_section(session):
    st.title("ECG evidence & report")
    st.write("Choose a traceable source, preserve the interpretation, then confirm the exact pairing.")
    st.radio("Review mode", ("fictional", "saved", "upload"), index=("fictional", "saved", "upload").index(st.session_state.draft_kind),
        format_func=lambda value: {"fictional": "Fictional demonstration", "saved": "Saved-evidence review", "upload": "Controlled ECG upload"}[value],
        horizontal=True, key="_source_kind", on_change=change_kind)
    if st.session_state.draft_kind == "upload":
        selected = upload_section(session)
        if selected is not None:
            report_section(session, selected, st.session_state.draft_selection, st.session_state.ecg_upload.inference)
        return
    options = source_options(st.session_state.draft_kind)
    if not options:
        controller.synchronize(session, st.session_state.draft_report, "unavailable", st.session_state.draft_schema)
        st.warning("No verified evidence options are currently available in this mode. No review can run.")
        return
    labels = {item.selection_id: item.title for item in options}
    ids = list(labels)
    if st.session_state.draft_selection not in ids:
        st.session_state.draft_selection = ids[0]
        st.session_state._source_choice = ids[0]
        st.session_state.draft_report = ""
        st.session_state._report_widget = ""
        invalidate()
    choice = st.selectbox("Evidence example", ids, index=ids.index(st.session_state.draft_selection),
        format_func=labels.get, key="_source_choice", on_change=change_source)
    try:
        selected = load_source(choice)
    except ApplicationFailure:
        session.publication = None
        st.warning("The selected evidence failed verification. No review is available.")
        return
    with st.container(border=True):
        st.caption("SELECTED SOURCE")
        st.write("**" + selected.option.title + "**")
        st.write("Fictional engineering evidence" if selected.option.kind == "fictional" else "Existing numerical research evidence · no patient identifier or source report supplied")
        st.caption("Evidence available" if selected.evidence["output_status"] == "available" else "Evidence output unavailable · scores remain missing")
        st.caption("This selection does not authenticate the report, patient or acquisition relationship. All clinical comparison prerequisites remain unresolved.")
        with st.expander("Inspect source identity and limitations"):
            st.text(selected.evidence["evidence_id"])
            st.text(selected.source_reference)
            st.text("\n".join(selected.evidence["limitations"]))
            st.json(selected.source_files)
    report_section(session, selected, choice)


def report_section(session, selected, choice, fresh_inference=None):
    st.subheader("AI-generated interpretation")
    if selected.option.kind == "fictional":
        st.button("Load existing fictional report", on_click=load_fictional_report, key="load_demo")
        st.caption("The optional example wording comes directly from an existing fictional fixture.")
    else:
        st.caption("Paste the report you explicitly intend to review with this selected ECG evidence. No matching clinical report is implied or supplied.")
    if "_report_widget" not in st.session_state:
        st.session_state._report_widget = st.session_state.draft_report
    st.text_area("Original report text", height=170,
        placeholder="Paste the original interpretation here…", key="_report_widget", on_change=change_input)
    st.selectbox("Parser schema", ("1.2", "1.1"), index=0 if st.session_state.draft_schema == "1.2" else 1,
        help="Version 1.2 preserves explicit temporal and mention metadata. The backend default is unchanged.",
        key="_parser_choice", on_change=change_schema)
    st.caption("Text is kept in this session only. PDF, Word and image report parsing are unavailable.")
    if st.button("Prepare sources", key="prepare_sources", disabled=session.submitted_fingerprint == session.current_fingerprint):
        controller.prepare(session, st.session_state.draft_report, choice, st.session_state.draft_schema, fresh_inference=fresh_inference)
        st.session_state._pairing_checkbox = False
    if session.prepared is not None and session.submitted_fingerprint != session.current_fingerprint:
        st.divider()
        st.subheader("Confirm this exact pairing")
        st.write("The report below will be reviewed alongside the selected evidence. This is a caller selection, not an authenticated clinical relationship.")
        st.text(session.prepared.report["original_report"])
        st.caption(str(len(session.prepared.report["claims"])) + " parsed claims · " + selected.option.title)
        st.checkbox("I explicitly select this report and evidence pair for an engineering review.", key="_pairing_checkbox", on_change=confirm)
        if st.button("Run review", type="primary", disabled=session.confirmation is None, key="run_review"):
            with st.spinner("Running source validation and explanation audit…"):
                controller.submit(session)
            st.session_state._next_section = "Results"
            st.rerun()
    if session.submitted_fingerprint == session.current_fingerprint:
        st.info("This snapshot has already been submitted. Open Results, edit the inputs, or reset to start a new analysis.")
    show_event(session)


def processing(session):
    st.title("Processing")
    st.write("Actual engineering stages, with no estimated percentages or inferred clinical success.")
    if st.session_state.draft_kind == "upload":
        st.write("Upload/inference stage: **" + st.session_state.ecg_upload.status.replace("_", " ") + "**")
    if not session.publication:
        show_event(session)
        st.info("No source-validated backend run is available. Prepare and confirm inputs in ECG & report.")
        return
    rows = []
    for stage in session.publication["pipeline"]["stages"]:
        status = "failed" if stage["error"] and stage["error"]["code"] == "execution_error" else stage["status"]
        rows.append(dict(Stage=stage["stage"].replace("_", " ").capitalize(), Status=status,
            Detail="Structured claims supplied; parsing happened before pairing" if stage["stage"] == "report_parsing" and status == "not_executed" else stage["reason"]))
    st.dataframe(rows, hide_index=True, width="stretch")
    st.caption("Report preparation and explanation audit are application operations outside these ten backend stage records. The synchronous backend has no live stage callback.")


def results(session):
    st.title("Review workspace")
    show_event(session)
    if not session.publication:
        st.info("No audited result is available. Start with ECG & report; failed or edited inputs never retain old results.")
        return
    publication = session.publication
    run = publication["pipeline"]
    bundle = publication["review"]
    if run["status"] == "completed_abstaining":
        st.info("Processing completed · clinical comparison abstained. Every supplied claim remains subject to review.")
    else:
        st.warning("Processing " + run["status"] + " · no final claim interpretations or scores were published.")
    cols = st.columns(3)
    cols[0].metric("Processing", "Completed · abstaining" if run["status"] == "completed_abstaining" else run["status"].replace("_", " "))
    cols[1].metric("Supplied claims", run["claim_count"] if run["claim_count"] is not None else "Unavailable")
    cols[2].metric("Source-bound explanation audit", audit_status_label(publication["audit"]["source_state"]))
    st.caption("Fictional engineering demonstration" if publication["source_kind"] == "fictional" else "Fresh inference on a checksum-matched uploaded ECG; caller-selected report pairing remains unauthenticated" if publication["source_kind"] == "upload" else "Saved numerical evidence with a caller-selected, unauthenticated report pairing")
    st.write("Attention labels guide an engineering review workflow. They do not rank patient risk, disease severity or medical urgency.")
    for index, item in enumerate(bundle["explanations"]):
        with st.container(border=True):
            primary = item["verification_attention"]["primary"].replace("_", " ")
            st.caption("ENGINEERING ATTENTION · " + primary.upper())
            if item["scope"] == "claim":
                claim = item["claim"]
                st.subheader("Claim " + str(index + 1))
                st.caption("UNVERIFIED SOURCE QUOTATION")
                st.text(claim["original_text"])
                st.write("Polarity: **" + claim["polarity"] + "** · Certainty: **" + claim["certainty"] + "** · Time: **" + (claim["temporal_context"] or "unavailable in source schema") + "**")
                st.write("Vocabulary: " + (claim["canonical_finding"] or "Unsupported vocabulary"))
                evidence = item["evidence"]
                if evidence["candidate_state"] == "candidate_score_available":
                    st.write("Uncalibrated model score: **" + repr(evidence["raw_uncalibrated_score"]) + "**")
                    st.caption("Original class-presence score. It does not establish diagnostic correctness or confidence in this report.")
                elif evidence["candidate_state"] == "unsupported_vocabulary":
                    st.write("No approved vocabulary mapping is available for this claim.")
                else:
                    st.write("Relevant model evidence is unavailable. A missing score is not a negative finding.")
                st.caption("Comparison: " + ", ".join(item["comparison_outcomes"] or []) + " · no clinical verdict")
            elif item["scope"] == "no_supplied_claims":
                st.subheader("No supplied claims available")
                st.write("Omission coverage is unassessed. An empty claim list does not establish a normal ECG or absence of a finding.")
            else:
                st.subheader("Blocked run or source validation")
                st.write("No trusted final claim, comparison outcome or score is available for this failed run.")
            st.write(next(s["text"] for s in item["statements"] if s["question"] == "abstention"))
            with st.expander("Read the source-bound explanation"):
                for statement in item["statements"]:
                    st.caption(statement["question"].replace("_", " ").upper())
                    st.write(statement["text"])
            with st.expander("Review reasons, missing evidence & inherited blockers"):
                st.write("All applicable attention categories")
                st.text("\n".join(item["verification_attention"]["categories"]))
                st.write("Review reasons")
                st.text("\n".join(item["review_reasons"]) or "Unavailable at this scope")
                st.write("Root blockers")
                st.text("\n".join(item["root_blockers"]) or "Unavailable from trusted source")
                st.write("Claim blockers")
                st.text("\n".join(item["claim_blockers"]) or "Not applicable at this scope")
                st.text("\n".join(item["layer_guard_reasons"]))
                st.json(item["reason_details"])
                st.text("\n".join(item["limitations"]))
            if item["trusted_intermediate_restrictions"]:
                with st.expander("Trusted intermediate restrictions · not final claim interpretations", expanded=True):
                    st.json(item["trusted_intermediate_restrictions"])
            with st.expander("Source trace & original labels"):
                st.caption("Report → Claim → Evidence → Validation → Review reason → Explanation")
                st.json(dict(explanation_id=item["explanation_id"], claim=item["claim"], evidence=item["evidence"],
                    trace=item["trace"], validation_failures=item["validation_failures"], untrusted_labels=item["untrusted_label_observations"]))


def limitations(session):
    st.title("Limitations & audit")
    st.write("Integrity and reproducibility checks establish the identity of supplied engineering data. They do not establish clinical correctness or authenticate a patient/acquisition relationship.")
    st.write("Parser interpretation requires manual review. Model scores are uncalibrated. Signal quality, clinical diagnostic validity, temporal applicability and source association remain unresolved. The initial vocabulary covers four rhythm findings only; unsupported terms remain explicit.")
    st.write("A matching source field can be retained; an inconsistent source/hash is rejected. Neither state is a supported or contradicted clinical verdict. Indeterminate, unavailable, unsupported and failed states are kept distinct.")
    st.write("Controlled fresh inference is available only for ten original checksum-matched PTB-XL validation recordings. Generic arrays/ECGs remain blocked by the original runner and evidence provenance contract. No treatment advice, clinical risk/urgency ranking or clinical validation is provided.")
    st.caption("Report/session data stays in memory. Upload jobs use isolated temporary files, removed after completion/failure where possible. Reset drops references; it does not promise secure memory or disk erasure. No permanent upload store, report persistence, shared source cache, export, URL data or private operational logging is implemented.")
    show_event(session)
    if session.publication:
        p = session.publication
        with st.expander("Versions, source identity and audit details"):
            st.json(dict(run_id=p["pipeline"]["run_id"], pipeline_schema=p["pipeline"]["schema_version"],
                pipeline_policy=p["pipeline"]["policy_version"], report_schema=p["original_request"]["report_payload"]["schema_version"],
                explanation_schema=p["review"]["schema_version"], explanation_version=p["review"]["explanation_version"],
                attention_policy=p["review"]["attention_policy_version"], sources=p["review"]["source_documents"],
                source_files=p["source_files"], audit=p["audit"]))
            st.caption("File SHA-256 hashes identify original bytes; canonical JSON hashes identify exact decoded objects. Neither is source authentication.")
        with st.expander("Original caller-selected association and confirmation"):
            st.json(p["original_request"]["association_payload"])
            st.json(p["confirmation"])
        if p.get("fresh_inference_receipt"):
            with st.expander("Uploaded ECG and fresh-worker evidence provenance"):
                st.json(p["fresh_inference_receipt"])
    else:
        st.info("Review-specific provenance appears here only after source validation and explanation audit.")


def main():
    st.set_page_config(page_title="CardioGuard · Evidence review", page_icon="∿", layout="wide", initial_sidebar_state="auto")
    initialize()
    style()
    session = st.session_state.review_session
    with st.sidebar:
        st.html('<div class="cg-brand"><span class="cg-mark">∿</span> CardioGuard</div>')
        st.caption("RESEARCH REVIEW WORKSPACE")
        st.write("")
        section = st.radio("Workspace", SECTIONS, key="section")
        st.divider()
        st.caption("SESSION STATUS")
        st.write(session.state.replace("_", " ").capitalize())
        st.button("Reset session", on_click=clear_session, width="stretch", key="reset_session")
        st.caption("Local only · Controlled research inference")
    st.caption(DISCLAIMER)
    if section == "Overview":
        overview()
    elif section == "ECG & report":
        input_section(session)
    elif section == "Processing":
        processing(session)
    elif section == "Results":
        results(session)
    else:
        limitations(session)


if __name__ == "__main__":
    main()
