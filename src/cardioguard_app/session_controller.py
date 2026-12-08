"""Per-session state machine; no shared source caches, files or duplicate execution."""
from dataclasses import dataclass, field
from uuid import uuid4

from cardioguard.integration_contract import payload_hash
from .application_events import ApplicationFailure, event
from . import review_adapter


@dataclass
class ReviewSession:
    analysis_id: str = field(default_factory=lambda: uuid4().hex)
    state: str = "draft"
    current_fingerprint: str | None = None
    prepared: review_adapter.PreparedReview | None = None
    confirmation: dict | None = None
    publication: dict | None = None
    application_event: dict | None = None
    submitted_fingerprint: str | None = None
    submission_count: int = 0


def synchronize(session, text, selection_id, schema_version):
    fingerprint = review_adapter.input_fingerprint(text, selection_id, schema_version)
    if fingerprint != session.current_fingerprint:
        session.analysis_id = uuid4().hex
        session.state = "draft"
        session.prepared = session.confirmation = session.publication = session.application_event = None
        session.submitted_fingerprint = None
        session.current_fingerprint = fingerprint
        return True
    return False


def _failed(session, failure):
    session.publication = None
    session.state = "blocked" if isinstance(failure, ApplicationFailure) else "failed"
    session.application_event = (failure.event if isinstance(failure, ApplicationFailure) else event("application_failed", "application_boundary", "failed")).to_dict()


def prepare(session, text, selection_id, schema_version, *, fresh_inference=None):
    synchronize(session, text, selection_id, schema_version)
    # An already submitted snapshot cannot be resubmitted by a rerun or repeated prepare click.
    if session.submitted_fingerprint == session.current_fingerprint:
        return
    session.publication = session.confirmation = session.application_event = None
    session.prepared = None
    session.state = "validating_inputs"
    try:
        if fresh_inference is None:
            session.prepared = review_adapter.prepare_review(text, selection_id, schema_version, session.analysis_id)
        else:
            session.prepared = review_adapter.prepare_review(text, selection_id, schema_version, session.analysis_id, fresh_inference=fresh_inference)
        session.state = "awaiting_pair_confirmation"
    except Exception as exc:
        _failed(session, exc)


def confirm_pairing(session, confirmed):
    session.confirmation = None
    if session.prepared is None or session.submitted_fingerprint == session.current_fingerprint:
        return
    if confirmed is True:
        session.confirmation = dict(confirmed=True, input_fingerprint=session.prepared.fingerprint,
            selection_id=session.prepared.selection_id, report_reference=session.prepared.report_reference,
            evidence_reference=session.prepared.source_reference,
            report_sha256=payload_hash(session.prepared.report), evidence_sha256=payload_hash(session.prepared.evidence),
            declaration="Caller explicitly selected this report/evidence pair for a local engineering review; identity and acquisition authenticity are not established")


def submit(session):
    if session.submitted_fingerprint is not None and session.submitted_fingerprint == session.current_fingerprint:
        return False
    session.publication = None
    session.application_event = None
    if session.prepared is None or session.confirmation is None:
        _failed(session, ApplicationFailure("pairing_required", "pairing_confirmation"))
        return False
    if session.prepared.fingerprint != session.current_fingerprint:
        _failed(session, ApplicationFailure("stale_pairing", "pairing_confirmation"))
        return False
    session.submitted_fingerprint = session.current_fingerprint
    session.submission_count += 1
    session.state = "running_review"
    try:
        publication = review_adapter.execute_review(session.prepared, session.confirmation, session.analysis_id)
        session.publication = publication
        if publication["pipeline"]["status"] == "completed_abstaining":
            session.state = "review_ready"
        else:
            session.state = "failed" if publication["pipeline"]["status"] == "execution_error" else "blocked"
            session.application_event = event("pipeline_blocked", "backend_pipeline", session.state).to_dict()
    except Exception as exc:
        _failed(session, exc)
    return True


def reset(session):
    """Drop this session's references; does not promise secure memory erasure."""
    replacement = ReviewSession()
    session.__dict__.clear()
    session.__dict__.update(replacement.__dict__)
