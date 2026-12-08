"""Explicit local-review allowlist. Reads trusted JSON only, never model/pickle files."""
from dataclasses import dataclass
import hashlib
import json
from pathlib import Path

from cardioguard.ecg_evidence import IMPLEMENTATION_HASHES, validate_ecg_evidence
from cardioguard.evidence_adapter import adapt_saved_inference
from cardioguard.integration_contract import payload_hash
from .application_events import ApplicationFailure

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = ROOT / "configs/app/review_sources.json"


@dataclass(frozen=True)
class SourceOption:
    selection_id: str
    title: str
    kind: str


@dataclass
class SelectedSource:
    option: SourceOption
    evidence: dict
    suggested_report: str | None
    source_reference: str
    source_files: list[dict]
    approval_scope: str


def _checked_file(reference, expected):
    path = (ROOT / reference).resolve()
    if ROOT not in path.parents or not path.is_file():
        raise ValueError("Unavailable allowlisted file")
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Allowlisted file integrity failure")
    return data


def load_source(selection_id):
    """Return a fresh verified snapshot; unknown/unapproved selections never resolve."""
    try:
        registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
        if registry["schema_version"] != "1.0" or registry["approval_scope"] != "local-engineering-review-only":
            raise ValueError("Unrecognized allowlist")
        row = next(r for r in registry["sources"] if r["selection_id"] == selection_id and r["enabled"] is True)
        option = SourceOption(row["selection_id"], row["title"], row["kind"])
        files = row["source_files"]
        documents = {item["role"]: _checked_file(item["path"], item["sha256"]) for item in files}
        if option.kind == "saved":
            # Reuse the unchanged offline adapter, then compare with the historical evidence snapshot.
            original = json.loads(documents["evidence"])['evidence']
            evidence = next(e for e in original if e["evidence_id"] == row["evidence_id"])
            implementation = [dict(path=p, sha256=h) for p, h in IMPLEMENTATION_HASHES.items()]
            for item in implementation:
                _checked_file(item["path"], item["sha256"])
            adapted = adapt_saved_inference(documents["inference"], reference=evidence["inference"]["source_report"]["path"],
                expected_sha256=evidence["inference"]["source_report"]["sha256"],
                bundle=json.loads(documents["bundle"]), implementation=implementation).model_dump(mode="json")
            if adapted != evidence or evidence["record"]["patient_id"] is not None:
                raise ValueError("Saved evidence differs or contains a patient identifier")
            suggested = None  # No real PTB-XL narrative is read or offered as a report.
        elif option.kind == "fictional":
            fixtures = json.loads(documents["fixtures"])
            case = next(c for c in fixtures["cases"] if c["case_id"] == row["fixture_case_id"] and c["fault"] is None)
            evidence = fixtures["evidence_fixtures"][case["evidence_fixture"]]
            suggested = case["options"]["report_payload"]["original_report"]
            if evidence["evidence_origin"] != "synthetic_example" or not fixtures["synthetic_only"]:
                raise ValueError("Not a fictional example")
        else:
            raise ValueError("Unsupported source kind")
        validate_ecg_evidence(evidence)
        if payload_hash(evidence) != row["evidence_canonical_sha256"]:
            raise ValueError("Evidence snapshot changed")
        return SelectedSource(option, evidence, suggested, row["source_reference"], files, registry["approval_scope"])
    except Exception:
        raise ApplicationFailure("source_unavailable", "evidence_selection") from None


def source_options(kind):
    """Expose only enabled items whose actual files and contracts validate now."""
    if kind not in ("saved", "fictional"):
        return ()
    try:
        rows = json.loads(REGISTRY.read_text(encoding="utf-8"))["sources"]
        options = []
        for row in rows:
            if row["kind"] == kind and row["enabled"] is True:
                try:
                    options.append(load_source(row["selection_id"]).option)
                except ApplicationFailure:
                    continue
        return tuple(options)
    except Exception:
        return ()
