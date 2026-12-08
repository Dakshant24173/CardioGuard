"""Thin verified backend calls. No normalization, new inference or decision logic."""
from copy import deepcopy
from dataclasses import dataclass

from cardioguard.ecg_evidence import validate_ecg_evidence
from cardioguard.integration_contract import ExplicitAssociation, payload_hash
from cardioguard.pipeline import run_pipeline, validate_pipeline_sources
from cardioguard.report_contracts import validate_report_claims
from cardioguard.report_parser import parse_report
from cardioguard.review_explanations import explain_sources, audit_review_sources
from .application_events import ApplicationFailure
from .demo_loader import load_source


@dataclass
class PreparedReview:
    report: dict
    evidence: dict
    selection_id: str
    source_reference: str
    source_files: list[dict]
    kind: str
    fingerprint: str
    report_reference: str
    fresh_inference: dict | None = None


def input_fingerprint(text, selection_id, schema_version):
    return payload_hash(dict(report_text=text, selection_id=selection_id, schema_version=schema_version))


def prepare_review(text, selection_id, schema_version, analysis_id, *, fresh_inference=None):
    if not isinstance(text, str) or not text.strip() or len(text) > 20000:
        raise ApplicationFailure("invalid_report", "report_validation")
    if schema_version not in ("1.1", "1.2"):
        raise ApplicationFailure("invalid_schema", "report_validation")
    if fresh_inference is None:
        selected = load_source(selection_id)
        evidence, reference, files, kind = selected.evidence, selected.source_reference, selected.source_files, selected.option.kind
    else:
        from .ecg_upload import validate_fresh_inference
        try:
            evidence = validate_fresh_inference(fresh_inference)
            if selection_id != "upload:" + payload_hash(evidence):
                raise ValueError("Different uploaded evidence")
            reference = "session://" + fresh_inference["request"]["job_id"] + "/evidence"
            files = [dict(path=reference, sha256=payload_hash(evidence), hash_kind="canonical_json"),
                     dict(path=fresh_inference["receipt"]["report_reference"], sha256=fresh_inference["receipt"]["report_sha256"], hash_kind="file_bytes")]
            kind = "upload"
        except Exception:
            raise ApplicationFailure("source_validation_failed", "fresh_evidence_validation") from None
    try:
        report = parse_report(text, report_id="app-report:" + analysis_id, schema_version=schema_version).model_dump(mode="json")
        validate_report_claims(report)
        validate_ecg_evidence(evidence)
    except Exception:
        raise ApplicationFailure("source_validation_failed", "source_preparation") from None
    return PreparedReview(report, evidence, selection_id, reference, files,
        kind, input_fingerprint(text, selection_id, schema_version), "session://" + analysis_id + "/report", deepcopy(fresh_inference))


def build_request(prepared, confirmation, analysis_id):
    """Bind the actual in-memory confirmation document, not a fabricated external attestation."""
    if confirmation is None or confirmation.get("input_fingerprint") != prepared.fingerprint or confirmation.get("confirmed") is not True:
        raise ApplicationFailure("pairing_required", "pairing_confirmation")
    if (input_fingerprint(prepared.report["original_report"], prepared.selection_id, prepared.report["schema_version"]) != prepared.fingerprint
            or confirmation.get("report_sha256") != payload_hash(prepared.report)
            or confirmation.get("evidence_sha256") != payload_hash(prepared.evidence)):
        raise ApplicationFailure("stale_pairing", "pairing_confirmation")
    if prepared.kind == "upload":
        from .ecg_upload import validate_fresh_inference
        source_evidence = validate_fresh_inference(prepared.fresh_inference)
    else:
        source_evidence = load_source(prepared.selection_id).evidence
    if payload_hash(source_evidence) != payload_hash(prepared.evidence):
        raise ApplicationFailure("stale_pairing", "pairing_confirmation")
    prefix = "session://" + analysis_id
    identity = dict(status="unavailable", namespace=None, report_identity=None, ecg_identity=None, source=None,
        reason="The caller-selected pair supplies no independently authenticated patient or acquisition relationship")
    association = dict(association_id="app-pair:" + analysis_id,
        origin="synthetic_example" if prepared.kind == "fictional" else "caller_asserted",
        report_id=prepared.report["report_id"], evidence_id=prepared.evidence["evidence_id"], ecg_record_id=prepared.evidence["record"]["ecg_id"],
        report_payload=dict(reference=prepared.report_reference, canonical_sha256=payload_hash(prepared.report)),
        evidence_payload=dict(reference=prepared.source_reference, canonical_sha256=payload_hash(prepared.evidence)),
        association_source=dict(path=prefix + "/pairing-confirmation", sha256=payload_hash(confirmation)),
        patient_identity=deepcopy(identity), acquisition_identity=deepcopy(identity))
    ExplicitAssociation.model_validate(association)
    return dict(report_mode="structured", report_payload=deepcopy(prepared.report), evidence_payload=deepcopy(prepared.evidence),
        association_payload=association, migrate_v11=False,
        references=dict(report=prepared.report_reference, evidence=prepared.source_reference, association=prefix + "/association"))


def execute_review(prepared, confirmation, analysis_id):
    request = build_request(prepared, confirmation, analysis_id)
    try:
        run = run_pipeline(**request).model_dump(mode="json")
        validate_pipeline_sources(run, **request)
    except Exception:
        raise ApplicationFailure("source_validation_failed", "pipeline_source_validation") from None
    sources = dict(pipeline=run, request=request)
    references = dict(pipeline="session://" + analysis_id + "/pipeline", request="session://" + analysis_id + "/original-request")
    try:
        bundle = explain_sources("pipeline", sources, references).model_dump(mode="json")
        audit = audit_review_sources(bundle, "pipeline", sources, references)
        expected = "validated" if run["status"] == "completed_abstaining" else "pipeline_failed"
        if audit["source_state"] != expected or bundle["source_state"] != expected:
            raise ValueError("No source-validated publication")
    except Exception:
        raise ApplicationFailure("explanation_audit_failed", "explanation_audit") from None
    # Only this audited publication crosses into the view. No unaudited partial scores escape.
    return dict(pipeline=run, review=bundle, audit=audit, original_request=request, confirmation=deepcopy(confirmation),
        source_files=deepcopy(prepared.source_files), source_kind=prepared.kind,
        fresh_inference_receipt=deepcopy(prepared.fresh_inference["receipt"]) if prepared.fresh_inference else None)
