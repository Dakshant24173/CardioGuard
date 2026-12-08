"""Independent annotation infrastructure. No parser, predictions or agreement scorer."""
from collections import Counter
import argparse
from contextlib import contextmanager
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

ROOT = Path(__file__).resolve().parents[2]
PROTOCOL = "phase53-independent-annotation-1.0"
SHA = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Identifier = Annotated[str, Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,79}$")]
Canonical = Literal["atrial_fibrillation", "sinus_bradycardia", "sinus_rhythm", "sinus_tachycardia"]
Role = Literal["annotator_a", "annotator_b", "adjudicator"]
Disposition = Literal["unreviewed", "contains_findings", "no_explicit_findings", "empty_report"]
FROZEN_PATHS = dict(protocol_sha256="docs/phase5_3_annotation_protocol.md", guidelines_sha256="docs/phase5_3_annotator_guidelines.md",
    adjudication_sha256="docs/phase5_3_adjudication_protocol.md", schema_sha256="artifacts/phase53/annotation_package.schema.json")


class AnnotationError(ValueError):
    """Only fixed error codes cross the CLI boundary, never clinical input values."""
    def __init__(self, code): self.code = code; super().__init__(code)


class SafeArgumentParser(argparse.ArgumentParser):
    def error(self, message):
        # argparse's normal message can echo arbitrary command-line input.
        self.exit(2, json.dumps(dict(status="rejected",error_code="invalid_cli_arguments",input_values_redacted=True))+"\n")


def encoded(value):
    return (json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False) + "\n").encode("utf-8")


def digest(data): return hashlib.sha256(data).hexdigest()
def text_hash(text): return digest(text.encode("utf-8"))


def aware(value):
    try: result = datetime.fromisoformat(value)
    except (TypeError, ValueError) as exc: raise AnnotationError("invalid_timestamp") from exc
    if result.tzinfo is None or result.utcoffset() is None: raise AnnotationError("timestamp_requires_timezone")
    return result


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class Span(StrictModel):
    start: int = Field(ge=0)
    end: int = Field(gt=0)
    text: str = Field(min_length=1)

    @model_validator(mode="after")
    def valid(self):
        if self.end <= self.start or self.end - self.start != len(self.text) or not self.text.strip(): raise AnnotationError("invalid_span")
        return self


class Attribute(StrictModel):
    span: Span
    attachment: Literal["local", "shared", "uncertain"]
    comment: str | None


class OtherAttribute(StrictModel):
    name: Identifier
    value: Attribute


class Attributes(StrictModel):
    rate: Attribute | None
    severity: Attribute | None
    lead_location: Attribute | None
    duration: Attribute | None
    other: list[OtherAttribute] | None


class Context(StrictModel):
    kind: Literal["temporal", "negation", "certainty", "heading", "scope", "other"]
    span: Span


class Finding(StrictModel):
    occurrence_id: Identifier
    source_span: Span
    mention_span: Span
    canonical_finding: Canonical | None
    finding_status: Literal["supported", "unsupported", "ambiguous", "unrecognized"]
    polarity: Literal["positive", "negative", "unknown", "ambiguous"]
    certainty: Literal["definite", "possible", "probable", "uncertain", "unknown"]
    temporal_context: Literal["current", "historical", "unspecified", "uncertain"]
    attributes: Attributes
    context_cues: list[Context]
    ambiguity_flags: list[Literal["finding", "polarity", "certainty", "temporal", "attributes", "scope", "source_span", "other"]]
    comments: str | None

    @model_validator(mode="after")
    def consistency(self):
        if (self.finding_status == "supported") != (self.canonical_finding is not None): raise AnnotationError("finding_status_conflict")
        if not self.source_span.start <= self.mention_span.start < self.mention_span.end <= self.source_span.end: raise AnnotationError("mention_outside_assertion")
        lo = self.mention_span.start - self.source_span.start
        if self.source_span.text[lo:lo + len(self.mention_span.text)] != self.mention_span.text: raise AnnotationError("mention_text_mismatch")
        if len(self.ambiguity_flags) != len(set(self.ambiguity_flags)): raise AnnotationError("duplicate_ambiguity_flag")
        if self.finding_status in {"ambiguous", "unrecognized"} and (not self.comments or not self.comments.strip()): raise AnnotationError("finding_comment_required")
        if self.finding_status == "ambiguous" and "finding" not in self.ambiguity_flags: raise AnnotationError("finding_ambiguity_flag_required")
        if self.polarity == "ambiguous" and ("polarity" not in self.ambiguity_flags or not self.comments or not self.comments.strip()): raise AnnotationError("polarity_ambiguity_requires_comment")
        for attribute in attribute_values(self):
            if attribute.attachment == "local" and not self.source_span.start <= attribute.span.start < attribute.span.end <= self.source_span.end: raise AnnotationError("local_attribute_outside_assertion")
            if attribute.attachment == "uncertain" and "attributes" not in self.ambiguity_flags: raise AnnotationError("attribute_ambiguity_flag_required")
        if self.attributes.other and len({a.name for a in self.attributes.other}) != len(self.attributes.other): raise AnnotationError("duplicate_attribute_name")
        return self


def attribute_values(finding):
    attrs = finding.attributes
    return [a for a in [attrs.rate, attrs.severity, attrs.lead_location, attrs.duration] if a is not None] + [a.value for a in attrs.other or []]


class Blinding(StrictModel):
    parser_predictions_seen: bool | None
    peer_labels_seen: bool | None
    working_independently: bool | None


class Reference(StrictModel):
    role: Literal["annotator_a", "annotator_b"]
    annotation_id: Identifier
    annotator_id: Identifier
    annotation_sha256: SHA


class Decision(StrictModel):
    decision_id: Identifier
    scope: Literal["occurrences", "report_disposition"]
    annotator_a_occurrence_ids: list[Identifier]
    annotator_b_occurrence_ids: list[Identifier]
    annotator_a_labels: list[Finding]
    annotator_b_labels: list[Finding]
    final_occurrence_ids: list[Identifier]
    annotator_a_report_disposition: Disposition | None
    annotator_b_report_disposition: Disposition | None
    final_report_disposition: Disposition | None
    disagreement_categories: list[Literal["no_disagreement", "extraction", "source_span", "canonical_finding", "polarity", "certainty", "temporal_context", "attributes", "unsupported_status", "ambiguity", "report_disposition", "other"]] = Field(min_length=1)
    rationale: str = Field(min_length=1)

    @model_validator(mode="after")
    def valid(self):
        if not self.rationale.strip(): raise AnnotationError("adjudication_rationale_required")
        if len(set(self.disagreement_categories)) != len(self.disagreement_categories): raise AnnotationError("duplicate_disagreement_category")
        if "no_disagreement" in self.disagreement_categories and len(self.disagreement_categories) != 1: raise AnnotationError("disagreement_category_conflict")
        if self.scope == "occurrences":
            if not (self.annotator_a_occurrence_ids or self.annotator_b_occurrence_ids or self.final_occurrence_ids): raise AnnotationError("empty_occurrence_decision")
            if any(x is not None for x in [self.annotator_a_report_disposition, self.annotator_b_report_disposition, self.final_report_disposition]): raise AnnotationError("unexpected_disposition_labels")
        elif any([self.annotator_a_occurrence_ids, self.annotator_b_occurrence_ids, self.annotator_a_labels, self.annotator_b_labels, self.final_occurrence_ids]) or any(x is None for x in [self.annotator_a_report_disposition, self.annotator_b_report_disposition, self.final_report_disposition]): raise AnnotationError("invalid_disposition_decision")
        return self


class AnnotationRecord(StrictModel):
    contract_type: Literal["cardioguard.independent_annotation"]
    schema_version: Literal["1.0"]
    protocol_version: Literal["phase53-independent-annotation-1.0"]
    protocol_sha256: SHA | None
    study_id: Identifier | None
    study_manifest_sha256: SHA | None
    annotation_id: Identifier | None
    annotation_version: Literal[1]
    report_id: Identifier | None
    source_sha256: SHA | None
    annotator_id: Identifier | None
    role: Role
    record_origin: Literal["unassigned", "fictional_infrastructure_fixture", "human_submission"]
    human_authorship_attested: bool
    created_at: str | None
    submitted_at: str | None
    submission_status: Literal["draft", "submitted"]
    report_disposition: Disposition
    findings: list[Finding]
    blinding: Blinding
    comments: str | None
    adjudication_references: list[Reference]
    decisions: list[Decision]

    @model_validator(mode="after")
    def valid(self):
        findings = self.findings
        if len({f.occurrence_id for f in findings}) != len(findings): raise AnnotationError("duplicate_occurrence_id")
        if [(f.source_span.start, f.mention_span.start) for f in findings] != sorted((f.source_span.start, f.mention_span.start) for f in findings): raise AnnotationError("occurrence_order_invalid")
        for index, finding in enumerate(findings):
            for other in findings[index + 1:]:
                a, b = finding.mention_span, other.mention_span
                if a.start < b.end and b.start < a.end: raise AnnotationError("overlapping_mentions")
                a, b = finding.source_span, other.source_span
                if a.start < b.end and b.start < a.end and (a.start, a.end) != (b.start, b.end): raise AnnotationError("prohibited_assertion_overlap")
        if self.role != "adjudicator" and (self.adjudication_references or self.decisions): raise AnnotationError("initial_annotation_cannot_contain_peer_labels")
        if self.created_at is not None: aware(self.created_at)
        if self.submission_status == "draft":
            if self.submitted_at is not None: raise AnnotationError("draft_has_submission_timestamp")
            return self
        for value in [self.protocol_sha256, self.study_id, self.study_manifest_sha256, self.annotation_id, self.report_id, self.source_sha256, self.annotator_id, self.created_at, self.submitted_at]:
            if value is None: raise AnnotationError("submitted_metadata_missing")
        if aware(self.submitted_at) < aware(self.created_at): raise AnnotationError("submission_precedes_creation")
        if self.record_origin == "unassigned": raise AnnotationError("submitted_origin_missing")
        if self.record_origin == "human_submission" and (not self.human_authorship_attested or self.blinding.working_independently is not True): raise AnnotationError("human_independence_attestation_missing")
        if self.record_origin == "fictional_infrastructure_fixture" and self.human_authorship_attested: raise AnnotationError("fictional_record_cannot_claim_human_authorship")
        if self.blinding.parser_predictions_seen is not False or self.blinding.peer_labels_seen is not (self.role == "adjudicator"): raise AnnotationError("blinding_attestation_invalid")
        if self.report_disposition == "unreviewed" or (self.report_disposition == "contains_findings") != bool(findings): raise AnnotationError("report_disposition_conflict")
        if self.role == "adjudicator" and (len(self.adjudication_references) != 2 or not self.decisions): raise AnnotationError("adjudication_requires_both_originals_and_decisions")
        return self


class Grouping(StrictModel):
    status: Literal["unavailable", "trusted"]
    pseudonymous_group_id: Identifier | None
    provenance_reference: str | None

    @model_validator(mode="after")
    def valid(self):
        if self.status == "unavailable" and (self.pseudonymous_group_id is not None or self.provenance_reference is not None): raise AnnotationError("unavailable_grouping_must_be_null")
        if self.status == "trusted" and (not self.pseudonymous_group_id or not self.provenance_reference or not self.provenance_reference.strip()): raise AnnotationError("trusted_grouping_requires_provenance")
        return self


class SourceReport(StrictModel):
    report_id: Identifier
    source_sha256: SHA
    text: str
    source_reference: str = Field(min_length=1)
    language: str | None
    language_status: Literal["unassessed", "coordinator_verified"]
    language_provenance: str | None
    patient_grouping: Grouping

    @model_validator(mode="after")
    def valid(self):
        if text_hash(self.text) != self.source_sha256: raise AnnotationError("source_hash_mismatch")
        return self


class Corpus(StrictModel):
    corpus_version: Literal["1.0"]
    data_classification: Literal["fictional", "clinical"]
    reports: list[SourceReport]


class Roster(StrictModel):
    annotator_a: Identifier | None
    annotator_b: Identifier | None
    adjudicator: Identifier | None


class Authorization(StrictModel):
    status: Literal["pending", "fixture_only", "approved"]
    authorization_reference: str | None
    privacy_review_reference: str | None
    access_control_attested: bool
    access_control_reference: str | None
    independence_coordinator_reference: str | None


class StudyManifest(StrictModel):
    contract_type: Literal["cardioguard.annotation_study"]
    schema_version: Literal["1.0"]
    protocol_version: Literal["phase53-independent-annotation-1.0"]
    study_id: Identifier
    status: Literal["prepared", "frozen_for_annotation"]
    data_classification: Literal["fictional", "clinical"]
    protocol_sha256: SHA
    guidelines_sha256: SHA
    adjudication_sha256: SHA
    schema_sha256: SHA
    protocol_frozen_at: str
    corpus_sha256: SHA
    eligible_report_ids: list[Identifier]
    roster: Roster
    authorization: Authorization
    frozen_at: str | None

    @model_validator(mode="after")
    def valid(self):
        aware(self.protocol_frozen_at)
        if len(set(self.eligible_report_ids)) != len(self.eligible_report_ids): raise AnnotationError("duplicate_eligible_report_id")
        if self.status == "frozen_for_annotation":
            people = list(self.roster.model_dump().values())
            if any(p is None for p in people) or len(set(people)) != 3: raise AnnotationError("three_distinct_roles_required")
            if not self.eligible_report_ids or self.frozen_at is None: raise AnnotationError("frozen_study_incomplete")
            aware(self.frozen_at)
            if aware(self.frozen_at) < aware(self.protocol_frozen_at): raise AnnotationError("study_precedes_protocol_freeze")
        elif self.frozen_at is not None: raise AnnotationError("prepared_study_has_freeze_timestamp")
        return self


class AnnotationPackage(StrictModel):
    study: StudyManifest
    corpus: Corpus
    annotations: list[AnnotationRecord]


def package_schema():
    return dict(AnnotationPackage.model_json_schema(), **{"$schema":"https://json-schema.org/draft/2020-12/schema", "$id":"urn:cardioguard:independent-annotation-package:1.0",
        "$comment":"Distinct human-annotation contract. Python package/source/adjudication validation adds cross-file hash, scope, privacy, blinding and immutability checks. No clinical or parser agreement is established."})


def frozen_hashes():
    freeze = read_json(ROOT / "artifacts/phase53/annotation_protocol_freeze.json")
    for key, name in FROZEN_PATHS.items():
        if digest((ROOT / name).read_bytes()) != freeze[key]: raise AnnotationError("annotation_protocol_or_schema_changed")
    if encoded(package_schema()) != (ROOT / FROZEN_PATHS["schema_sha256"]).read_bytes(): raise AnnotationError("schema_implementation_mismatch")
    return {key:freeze[key] for key in list(FROZEN_PATHS) + ["protocol_frozen_at"]}


def empty_annotation(role, hashes):
    return dict(contract_type="cardioguard.independent_annotation", schema_version="1.0", protocol_version=PROTOCOL,
        protocol_sha256=hashes["protocol_sha256"], study_id=None, study_manifest_sha256=None, annotation_id=None, annotation_version=1,
        report_id=None, source_sha256=None, annotator_id=None, role=role, record_origin="unassigned", human_authorship_attested=False,
        created_at=None, submitted_at=None, submission_status="draft", report_disposition="unreviewed", findings=[],
        blinding=dict(parser_predictions_seen=None, peer_labels_seen=None, working_independently=None), comments=None, adjudication_references=[], decisions=[])


def source_access(study):
    if study.data_classification == "fictional":
        if study.authorization.status != "fixture_only": raise AnnotationError("fictional_authorization_required")
    else:
        auth = study.authorization
        if auth.status != "approved" or auth.access_control_attested is not True or any(not v or not v.strip() for v in [auth.authorization_reference, auth.privacy_review_reference, auth.access_control_reference, auth.independence_coordinator_reference]): raise AnnotationError("clinical_source_access_not_authorized")


def check_span(span, text):
    if span.end > len(text) or text[span.start:span.end] != span.text: raise AnnotationError("source_span_mismatch")


def check_record_source(record, source):
    if record.source_sha256 != source.source_sha256 or record.report_id != source.report_id: raise AnnotationError("annotation_source_identity_mismatch")
    if record.submission_status == "submitted":
        if record.report_disposition == "empty_report" and source.text.strip(): raise AnnotationError("nonempty_source_marked_empty")
        if record.report_disposition != "empty_report" and not source.text.strip(): raise AnnotationError("empty_source_disposition_invalid")
    for finding in record.findings:
        for span in [finding.source_span, finding.mention_span] + [c.span for c in finding.context_cues] + [a.span for a in attribute_values(finding)]: check_span(span, source.text)


def _check_adjudication(record, originals):
    by_role = {}
    for ref in record.adjudication_references:
        if ref.role in by_role or ref.annotation_sha256 not in originals: raise AnnotationError("invalid_adjudication_reference")
        original = originals[ref.annotation_sha256]
        if original.role != ref.role or original.annotation_id != ref.annotation_id or original.annotator_id != ref.annotator_id or original.report_id != record.report_id or original.source_sha256 != record.source_sha256: raise AnnotationError("adjudication_reference_identity_mismatch")
        if aware(record.created_at) < aware(original.submitted_at): raise AnnotationError("adjudication_precedes_initial_submission")
        by_role[ref.role] = original
    if set(by_role) != {"annotator_a", "annotator_b"}: raise AnnotationError("both_initial_annotations_required")
    a, b = by_role["annotator_a"], by_role["annotator_b"]
    lists = {"a":{f.occurrence_id:f for f in a.findings}, "b":{f.occurrence_id:f for f in b.findings}, "final":{f.occurrence_id:f for f in record.findings}}
    covered = {key:[] for key in lists}; disposition_decisions = 0
    if len({d.decision_id for d in record.decisions}) != len(record.decisions): raise AnnotationError("duplicate_decision_id")
    for decision in record.decisions:
        if decision.scope == "report_disposition":
            disposition_decisions += 1
            if (decision.annotator_a_report_disposition, decision.annotator_b_report_disposition, decision.final_report_disposition) != (a.report_disposition, b.report_disposition, record.report_disposition): raise AnnotationError("disposition_snapshot_mismatch")
            equal = a.report_disposition == b.report_disposition == record.report_disposition
        else:
            for key, ids, snapshots in [("a", decision.annotator_a_occurrence_ids, decision.annotator_a_labels), ("b", decision.annotator_b_occurrence_ids, decision.annotator_b_labels)]:
                if any(i not in lists[key] for i in ids) or [lists[key][i] for i in ids] != snapshots: raise AnnotationError("original_annotation_snapshot_mismatch")
                covered[key] += ids
            covered["final"] += decision.final_occurrence_ids
            values = lambda rows:[f.model_dump(exclude={"occurrence_id"}) for f in rows]
            if any(i not in lists["final"] for i in decision.final_occurrence_ids): raise AnnotationError("invalid_final_occurrence_reference")
            equal = values(decision.annotator_a_labels) == values(decision.annotator_b_labels) == values([lists["final"][i] for i in decision.final_occurrence_ids])
        if ("no_disagreement" in decision.disagreement_categories) != equal: raise AnnotationError("disagreement_hidden_or_invented")
    if disposition_decisions != 1: raise AnnotationError("one_report_disposition_decision_required")
    for key in lists:
        if Counter(covered[key]) != Counter(lists[key].keys()): raise AnnotationError("adjudication_occurrence_coverage_invalid")


def validate_package(study_payload, corpus_payload, annotations, hashes, study_sha256, corpus_sha256):
    study = StudyManifest.model_validate(study_payload)
    source_access(study)
    for name, expected in hashes.items():
        if getattr(study, name) != expected: raise AnnotationError("study_protocol_hash_mismatch")
    if study.corpus_sha256 != corpus_sha256: raise AnnotationError("corpus_file_hash_mismatch")
    corpus = Corpus.model_validate(corpus_payload)
    if corpus.data_classification != study.data_classification: raise AnnotationError("corpus_provenance_conflict")
    sources = {r.report_id:r for r in corpus.reports}
    if len(sources) != len(corpus.reports): raise AnnotationError("duplicate_source_report_id")
    if list(sources) != study.eligible_report_ids: raise AnnotationError("eligible_report_set_mismatch")
    if study.status == "frozen_for_annotation" and any(r.language != "en" or r.language_status != "coordinator_verified" or not r.language_provenance for r in corpus.reports): raise AnnotationError("language_eligibility_unverified")
    records = {sha:AnnotationRecord.model_validate(payload) for sha,payload in annotations.items()}
    ids, units, originals = set(), set(), {}
    for sha, record in records.items():
        if digest(encoded(record.model_dump(mode="json"))) != sha: raise AnnotationError("record_content_hash_mismatch")
        if record.submission_status != "submitted": raise AnnotationError("store_accepts_submitted_records_only")
        if record.annotation_id in ids or (record.report_id,record.role) in units: raise AnnotationError("duplicate_annotation_submission")
        ids.add(record.annotation_id); units.add((record.report_id,record.role))
        if study.status != "frozen_for_annotation" or record.study_id != study.study_id or record.study_manifest_sha256 != study_sha256 or record.protocol_sha256 != study.protocol_sha256: raise AnnotationError("annotation_study_freeze_mismatch")
        if getattr(study.roster, record.role) != record.annotator_id: raise AnnotationError("annotator_roster_mismatch")
        if aware(record.created_at) < aware(study.frozen_at): raise AnnotationError("annotation_precedes_study_freeze")
        if record.report_id not in sources: raise AnnotationError("report_not_in_eligible_cohort")
        expected_origin = "fictional_infrastructure_fixture" if study.data_classification == "fictional" else "human_submission"
        if record.record_origin != expected_origin: raise AnnotationError("annotation_provenance_conflict")
        check_record_source(record, sources[record.report_id])
        if record.role != "adjudicator": originals[sha] = record
    expected_initial = {(rid,role) for rid in sources for role in ["annotator_a","annotator_b"]}
    initial_complete = bool(sources) and expected_initial.issubset(units)
    for record in records.values():
        if record.role == "adjudicator":
            if not initial_complete: raise AnnotationError("both_complete_initial_cohorts_required")
            if aware(record.created_at) < max(aware(r.submitted_at) for r in originals.values()): raise AnnotationError("adjudication_precedes_complete_cohort_seal")
            _check_adjudication(record, originals)
    adjudicated = sum(r.role == 'adjudicator' for r in records.values())
    status = "adjudicated" if initial_complete and adjudicated == len(sources) else "adjudication_in_progress" if adjudicated else "ready_for_adjudication" if initial_complete else "awaiting_initial_annotations"
    return dict(status=status, source_reports=len(sources),
        submitted_records=len(records), initial_submissions=sum(r.role != 'adjudicator' for r in records.values()), adjudications=sum(r.role == 'adjudicator' for r in records.values()),
        independent_human_submissions=sum(r.record_origin=='human_submission' and r.role!='adjudicator' for r in records.values()),
        fictional_records=sum(r.record_origin=='fictional_infrastructure_fixture' for r in records.values()), both_complete_initial_cohorts=initial_complete,
        agreement_calculated=False, clinical_or_parser_performance_calculated=False)


def read_json(path):
    try: return json.loads(Path(path).read_bytes().decode("utf-8-sig"))
    except (OSError, UnicodeError, ValueError) as exc: raise AnnotationError("json_unavailable_or_invalid") from exc


def _local_file(directory, name):
    path = directory / name
    if path.is_symlink() or not path.resolve().is_relative_to(directory.resolve()): raise AnnotationError("package_path_escape")
    return path


def load_package(directory, *, own_lock=False):
    directory = Path(directory).resolve()
    if not own_lock and (directory / ".annotation-write.lock").exists(): raise AnnotationError("package_write_in_progress")
    study_path = _local_file(directory, "study_manifest.json")
    study_payload = read_json(study_path)
    source_access(StudyManifest.model_validate(study_payload))  # Clinical access gate precedes opening source text.
    corpus_path = _local_file(directory, "sources.json")
    corpus = read_json(corpus_path)
    store = _local_file(directory, "submissions")
    records = {}
    if store.exists():
        for path in sorted(store.iterdir()):
            if path.is_symlink() or not path.is_file() or path.suffix != ".json": raise AnnotationError("invalid_submission_store_entry")
            raw = path.read_bytes(); sha = digest(raw)
            if path.name != sha + ".json": raise AnnotationError("submitted_file_hash_mismatch")
            records[sha] = read_json(path)
    return study_payload, corpus, records, digest(study_path.read_bytes()), digest(corpus_path.read_bytes())


def validate_disk(directory):
    study, corpus, records, sh, ch = load_package(directory)
    return validate_package(study, corpus, records, frozen_hashes(), sh, ch)


def writable(directory):
    path = Path(directory).resolve()
    if not any(path.is_relative_to(base.resolve()) and path != base.resolve() for base in [ROOT / ".tmp", ROOT / "data/raw/private-annotations"]): raise AnnotationError("write_destination_not_private_or_temporary")
    return path


@contextmanager
def package_lock(directory):
    directory = writable(directory)
    lock = directory / ".annotation-write.lock"
    try:
        with lock.open("xb") as stream: stream.write(b"exclusive annotation operation\n")
    except FileExistsError as exc: raise AnnotationError("package_write_in_progress") from exc
    try: yield directory
    finally: lock.unlink()


def submit_annotation(directory, payload):
    with package_lock(directory) as directory:
        study, corpus, records, sh, ch = load_package(directory, own_lock=True)
        record = AnnotationRecord.model_validate(payload)
        data = encoded(record.model_dump(mode="json")); sha = digest(data)
        if sha in records: raise AnnotationError("duplicate_annotation_submission")
        result = validate_package(study, corpus, dict(records, **{sha:record.model_dump(mode='json')}), frozen_hashes(), sh, ch)
        store = _local_file(directory, "submissions"); store.mkdir(exist_ok=True)
        with (store / (sha + ".json")).open("xb") as stream: stream.write(data)
        return dict(result, submitted_file_sha256=sha)


def export_workspace(directory, role, output_dir):
    if role not in {"annotator_a", "annotator_b", "adjudicator"}: raise AnnotationError("invalid_role")
    with package_lock(directory) as directory:
        study, corpus, records, sh, ch = load_package(directory, own_lock=True)
        hashes = frozen_hashes(); result = validate_package(study, corpus, records, hashes, sh, ch)
        if study["status"] != "frozen_for_annotation": raise AnnotationError("study_not_frozen")
        if role == "adjudicator" and not result["both_complete_initial_cohorts"]: raise AnnotationError("both_complete_initial_cohorts_required")
        destination = writable(output_dir)
        if destination.is_relative_to(directory) or directory.is_relative_to(destination): raise AnnotationError("workspace_must_be_separate")
        if destination.exists(): raise AnnotationError("workspace_destination_must_be_new")
        plans = {"sources.json":(directory / "sources.json").read_bytes(), "assignment.json":encoded(dict(study_id=study['study_id'],study_manifest_sha256=sh,role=role,
            annotator_id=study['roster'][role],eligible_report_ids=study['eligible_report_ids'],protocol_version=PROTOCOL,**hashes,parser_predictions_included=False,peer_labels_included=role=='adjudicator'))}
        for key, name in FROZEN_PATHS.items():
            plans['instructions/' + Path(name).name] = (ROOT / name).read_bytes()
        originals = {sha:r for sha,r in records.items() if r['role']!='adjudicator'}
        for index, source in enumerate(corpus['reports']):
            draft = empty_annotation(role, hashes)
            draft.update(study_id=study['study_id'],study_manifest_sha256=sh,report_id=source['report_id'],source_sha256=source['source_sha256'],
                annotator_id=study['roster'][role],created_at=datetime.now(timezone.utc).isoformat())
            if role == 'adjudicator':
                draft['adjudication_references']=[dict(role=r['role'],annotation_id=r['annotation_id'],annotator_id=r['annotator_id'],annotation_sha256=sha) for sha,r in originals.items() if r['report_id']==source['report_id']]
            plans[f'drafts/{index + 1:05d}.json'] = encoded(draft)
        if role == 'adjudicator':
            for sha in originals: plans['originals/'+sha+'.json']=(directory/'submissions'/(sha+'.json')).read_bytes()
        destination.mkdir(parents=True)
        for name, data in plans.items():
            path = destination / name; path.parent.mkdir(exist_ok=True)
            with path.open('xb') as stream: stream.write(data)
        return dict(exported_reports=len(corpus['reports']),role=role,parser_predictions_included=False,peer_labels_included=role=='adjudicator',independent_annotations_created=False)
