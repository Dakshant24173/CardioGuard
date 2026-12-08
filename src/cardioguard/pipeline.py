"""Coordinate unchanged parsing/validation/integration/comparison interfaces."""
from copy import deepcopy
import hashlib

from pydantic import ValidationError

from cardioguard.ecg_evidence import validate_ecg_evidence
from cardioguard.evidence_comparison import compare_evidence, validate_comparison_sources
from cardioguard.integration_contract import payload_hash
from cardioguard.pipeline_contract import (
    STAGES, InputTrace, StageResult, execution_summary, explanation_references, validate_pipeline_run,
)
from cardioguard.report_contracts import validate_report_claims
from cardioguard.report_ecg_integration import integrate_report_ecg, validate_integration_sources
from cardioguard.report_parser import parse_report


def _safe_json(value):
    try:
        payload_hash(value)
        return deepcopy(value)
    except (TypeError, ValueError):
        return {"unsupported_python_type": type(value).__name__}


def _input_trace(name, value, reference, kind):
    digest = None
    if value is None:
        note = "Required input was not supplied"
    else:
        try:
            digest = hashlib.sha256(value.encode("utf-8")).hexdigest() if kind == "utf8_text" else payload_hash(value)
            note = "Source content hash; not authenticated identity or original JSON file formatting"
        except (AttributeError, TypeError, ValueError):
            note = "Input cannot be hashed as supported JSON/UTF-8 text; no hash invented"
    return InputTrace(name=name, reference=reference, status="available" if digest is not None else "unavailable",
                      hash_kind=kind if digest is not None else "unavailable", sha256=digest, note=note)


def _error(exc):
    if isinstance(exc, ValidationError):
        details = sorted(("/".join(str(x) for x in e["loc"]) + ": " + e["msg"]) for e in exc.errors(include_input=False, include_url=False))
        message = "; ".join(details)
    else:
        message = str(exc) or type(exc).__name__
    return dict(code="input_rejected" if isinstance(exc, (ValueError, TypeError)) else "execution_error",
                error_type=type(exc).__name__, message=message)


def _stage_records():
    return {name: StageResult(stage=name, status="not_executed", reason="Required preceding stage has not completed", error=None, output_sha256=None) for name in STAGES}


def _set(stages, name, status, reason, *, error=None, digest=None):
    stages[name] = StageResult(stage=name, status=status, reason=reason, error=error, output_sha256=digest)


def _execute(stages, name, action, reason):
    try:
        value = action()
        payload = value.model_dump(mode="json") if hasattr(value, "model_dump") else value
        if not isinstance(payload, dict):
            raise TypeError("Stage did not return a structured payload")
        _set(stages, name, "completed", reason, digest=payload_hash(payload))
        return payload
    except Exception as exc:
        _set(stages, name, "rejected", "Stage rejected or failed; dependent stages will not execute", error=_error(exc))
        return None


def _finish(request, traces, mode, stages, report=None, integration=None, comparison=None):
    ordered = [stages[name] for name in STAGES]
    errors = [s.error for s in ordered if s.error is not None]
    status = "execution_error" if any(e.code == "execution_error" for e in errors) else "rejected" if errors else "completed_abstaining"
    count = len(comparison.claims) if comparison is not None else None
    outcomes = comparison.outcome_counts if comparison is not None else None
    data = dict(contract_type="cardioguard.pipeline_run", schema_version="1.0", policy_version="phase44-orchestration-1.0",
        request=request, inputs=[t.model_dump(mode="json") for t in traces], report_mode=mode, status=status,
        stages=[s.model_dump(mode="json") for s in ordered], report_claims=report,
        report_claims_sha256=payload_hash(report) if report is not None else None,
        integration=integration.model_dump(mode="json") if integration is not None else None,
        comparison=comparison.model_dump(mode="json") if comparison is not None else None,
        claim_count=count, outcome_counts=outcomes, explanation_references=explanation_references(comparison) if comparison is not None else [],
        abstention_reasons=comparison.inherited_root_blockers if comparison is not None else integration.abstention_reasons if integration is not None else ["pipeline_required_stage_failed"],
        is_synthetic=comparison.is_synthetic if comparison is not None else integration.is_synthetic if integration is not None else None,
        execution_summary=execution_summary(status, ordered, count, outcomes), automatic_clinical_comparisons=0,
        clinical_verdict=None, not_a_clinical_verdict=True)
    return validate_pipeline_run(dict(data, run_id="pipeline1:" + payload_hash(data)))


def loading_failure(request, traces, errors):
    """CLI input-file boundary: retain errors without converting malformed data to empty claims."""
    stages = _stage_records()
    unavailable = all(e["code"] == "input_unavailable" for e in errors)
    error = dict(code="execution_error" if any(e["code"] == "execution_error" for e in errors) else "input_unavailable" if unavailable else "input_rejected",
                 error_type="InputLoadingError", message="; ".join(e["message"] for e in errors))
    _set(stages, "input_loading", "unavailable" if unavailable else "rejected", "Required input file could not be loaded", error=error)
    mode = request.get("report_mode")
    return _finish(request, traces, mode if mode in ("structured", "raw_text") else "invalid", stages)


def run_pipeline(*, report_mode, evidence_payload=None, association_payload=None, report_payload=None,
                 report_text=None, report_id=None, parser_schema_version=None, migrate_v11=False, references=None):
    """Run existing components; association hashes must match the exact supplied/parsed report.

    Raw mode requires an explicit report ID. Its default schema is the existing
    parser default 1.1. Callers must predeclare the corresponding association;
    this function never builds, repairs or authenticates one.
    """
    evidence_payload, association_payload, report_payload, report_text = deepcopy((evidence_payload, association_payload, report_payload, report_text))
    request = _safe_json(dict(report_mode=report_mode, report_id=report_id, parser_schema_version=parser_schema_version,
                              migrate_v11=migrate_v11, references=references))
    mode = report_mode if isinstance(report_mode, str) and report_mode in ("structured", "raw_text") else "invalid"
    stages = _stage_records()
    _set(stages, "input_loading", "completed", "Caller-supplied objects received; no input file access or model execution")
    refs = {name: "caller:" + name for name in ("report", "evidence", "association")}
    if isinstance(references, dict):
        for name in refs:
            if name in references:
                refs[name] = references[name] if isinstance(references[name], str) and references[name].strip() else None
    report_source = report_text if mode == "raw_text" else report_payload
    traces = [_input_trace("report", report_source, refs["report"], "utf8_text" if mode == "raw_text" else "canonical_json"),
              _input_trace("evidence", evidence_payload, refs["evidence"], "canonical_json"),
              _input_trace("association", association_payload, refs["association"], "canonical_json")]
    try:
        if mode == "invalid": raise ValueError("report_mode must be explicitly structured or raw_text")
        if type(migrate_v11) is not bool: raise TypeError("Migration must be an explicit boolean")
        if references is not None and (not isinstance(references, dict) or set(references) - refs.keys() or any(v is None for v in refs.values())):
            raise ValueError("Input references must be nonempty strings for report/evidence/association")
        if mode == "structured" and (report_text is not None or report_id is not None or parser_schema_version is not None):
            raise ValueError("Structured mode cannot request reparsing, raw text or report-ID/schema overrides")
        if mode == "raw_text":
            if report_payload is not None: raise ValueError("Raw and structured report inputs are ambiguous")
            if not isinstance(report_id, str) or not report_id.strip(): raise ValueError("Raw mode requires an explicit nonempty report_id")
            if parser_schema_version not in (None, "1.1", "1.2"): raise ValueError("Unsupported parser schema version")
        _set(stages, "input_selection", "completed", "Explicit input mode/options selected without guessing an association", digest=payload_hash(request))
    except Exception as exc:
        _set(stages, "input_selection", "rejected", "Invalid or ambiguous input options", error=_error(exc))
        return _finish(request, traces, mode, stages)
    prepared = report_payload
    if mode == "structured":
        _set(stages, "report_parsing", "not_executed", "Structured claims supplied; existing parser is not called")
    elif report_text is None:
        _set(stages, "report_parsing", "unavailable", "Raw report text was not supplied",
             error=dict(code="input_unavailable", error_type="MissingReportText", message="Required raw report text is unavailable"))
    else:
        prepared = _execute(stages, "report_parsing", lambda: parse_report(report_text, report_id=report_id, schema_version=parser_schema_version or "1.1"),
                            "Existing deterministic parser completed; its uncertainty and exact source text are retained")
    report = None
    if prepared is not None:
        validated = _execute(stages, "report_validation", lambda: validate_report_claims(prepared), "Original strict ReportClaims validator completed")
        if validated is not None: report = deepcopy(prepared)  # preserve exact optional-field presence
    elif mode == "structured":
        _set(stages, "report_validation", "unavailable", "Structured report was not supplied",
             error=dict(code="input_unavailable", error_type="MissingReportClaims", message="Required ReportClaims payload is unavailable"))
    if evidence_payload is None:
        _set(stages, "evidence_validation", "unavailable", "ECG evidence was not supplied",
             error=dict(code="input_unavailable", error_type="MissingECGEvidence", message="Required ECG Evidence payload is unavailable"))
        evidence = None
    else:
        evidence = _execute(stages, "evidence_validation", lambda: validate_ecg_evidence(evidence_payload),
                            "Original strict ECG Evidence validator completed independently; no adapter or inference was guessed")
    if report is None or evidence is None: return _finish(request, traces, mode, stages, report=report)
    if association_payload is None:
        _set(stages, "integration", "rejected", "Explicit caller association is required",
             error=dict(code="input_rejected", error_type="MissingAssociation", message="No automatic report/ECG association is permitted"))
        return _finish(request, traces, mode, stages, report=report)
    candidate = _execute(stages, "integration", lambda: integrate_report_ecg(report, evidence_payload, association_payload, migrate_v11=migrate_v11),
                         "Existing Phase 4.2 integration constructed; source validation is still required")
    if candidate is None: return _finish(request, traces, mode, stages, report=report)
    validated = _execute(stages, "integration_validation", lambda: validate_integration_sources(candidate, report, evidence_payload),
                         "Integration reconstructed against both original source payloads")
    if validated is None: return _finish(request, traces, mode, stages, report=report)
    from cardioguard.integration_contract import validate_report_ecg_integration
    integration = validate_report_ecg_integration(validated)
    namespace = payload_hash(dict(request=request, inputs=[t.model_dump(mode="json") for t in traces]))
    candidate = _execute(stages, "comparison", lambda: compare_evidence(validated, report, evidence_payload,
                         integration_reference="pipeline://" + namespace + "/integration"),
                         "Existing Phase 4.3 comparison constructed; full source validation is still required")
    if candidate is None: return _finish(request, traces, mode, stages, report=report, integration=integration)
    validated = _execute(stages, "comparison_validation", lambda: validate_comparison_sources(candidate, integration.model_dump(mode="json"), report, evidence_payload),
                         "Comparison reconstructed against integration and both original source payloads")
    if validated is None: return _finish(request, traces, mode, stages, report=report, integration=integration)
    from cardioguard.comparison_contract import validate_evidence_comparison
    comparison = validate_evidence_comparison(validated)
    _set(stages, "comparison", "abstained", "Engineering observation completed; inherited policy requires clinical abstention", digest=payload_hash(validated))
    projection = dict(claim_count=len(comparison.claims), outcome_counts=comparison.outcome_counts, explanation_references=explanation_references(comparison))
    _set(stages, "finalization", "completed", "Existing comparison counts/explanations referenced without clinical reinterpretation", digest=payload_hash(projection))
    return _finish(request, traces, mode, stages, report=report, integration=integration, comparison=comparison)


def validate_pipeline_sources(payload, **original_inputs):
    """Reproduce the run against exact original call inputs; hashes are not authentication."""
    record = validate_pipeline_run(payload)
    expected = run_pipeline(**original_inputs)
    if record.model_dump(mode="json") != expected.model_dump(mode="json"):
        raise ValueError("Pipeline differs from original inputs, stage execution or current orchestration policy")
    return record
