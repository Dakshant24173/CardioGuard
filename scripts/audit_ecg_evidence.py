"""Offline Phase 4.1 audit/schema generation from hash-verified saved JSON only."""
import argparse
from copy import deepcopy
import csv
from decimal import Decimal
import hashlib
import json
from pathlib import Path
import pickletools
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cardioguard.ecg_evidence import (
    CLASSES, IMPLEMENTATION_HASHES, TARGETS, ECGEvidence,
    serialize_ecg_evidence, validate_ecg_evidence,
)
from cardioguard.evidence_adapter import adapt_saved_inference


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(path, expected):
    if sha256(path) != expected:
        raise ValueError("Protected source/artifact hash mismatch: " + str(path))


def synthetic_examples(template):
    """Clearly marked fictitious metadata/scores; no waveform or model execution."""
    good = template.model_dump()
    good.update(evidence_id="synthetic:available", evidence_origin="synthetic_example")
    good["record"].update(ecg_id="synthetic-001", record_path="synthetic/fixture", dataset="synthetic", dataset_release=None,
        patient_id=None, strat_fold=None, input_files=[dict(path="fixture." + ext, sha256="0" * 64) for ext in ["hea", "dat"]], metadata_sha256="0" * 64)
    good["inference"]["source_report"] = dict(path="synthetic/fixture.json", sha256="0" * 64)
    good["input_validation"]["basis"] = "Synthetic metadata fixture; no waveform checked or model executed"
    for score in good["scores"]:
        score["raw_probability"] = 0.2
    for target in good["approved_targets"]:
        target["raw_probability"] = 0.2
    uncertain = deepcopy(good)
    uncertain["evidence_id"] = "synthetic:uncertain-scores-and-time"
    for item in uncertain["scores"] + uncertain["approved_targets"]:
        item["raw_probability"] = 0.5
    uncertain["recording_time"].update(status="unreliable", raw_value="2000-01-01 10:00:00",
        source=dict(path="synthetic/metadata.csv", sha256="0" * 64), source_field="recording_date",
        reason="Fictitious timezone-naive date; usable time and interval remain null")
    unavailable = deepcopy(good)
    unavailable.update(evidence_id="synthetic:unavailable", output_status="unavailable", output_unavailable_reason="No saved model output exists",
        scores=[], preprocessing=None, inference=None)
    unavailable["input_validation"] = dict(status="unavailable", basis="Synthetic missing input", reasons=["Waveform unavailable"])
    unavailable["signal"] = {key: None for key in good["signal"]}
    for t in unavailable["approved_targets"]:
        t["raw_probability"] = None
    invalid_input = deepcopy(unavailable)
    invalid_input["evidence_id"] = "synthetic:invalid-input"
    invalid_input["input_validation"] = dict(status="invalid", basis="Synthetic failed validation metadata", reasons=["One NaN reported; raw nonfinite value is not serialized"])
    invalid_input["signal"] = deepcopy(good["signal"])
    invalid_input["signal"]["nan_values"] = 1
    invalid_input["output_unavailable_reason"] = "Invalid input cannot provide model evidence"
    unsupported = deepcopy(unavailable)
    unsupported["evidence_id"] = "synthetic:unsupported-frequency"
    unsupported["input_validation"] = dict(status="unsupported", basis="Synthetic unsupported input metadata", reasons=["500 Hz unsupported; no resampling"])
    unsupported["signal"].update(sampling_frequency_hz=500.0, sample_count=5000, duration_seconds=10.0)
    contradiction = deepcopy(good)
    contradiction["approved_targets"][0]["raw_probability"] = 0.9
    examples = [dict(case_id=name, expected_valid=True, evidence=value) for name, value in [
        ("synthetic_available", good), ("uncertain_raw_scores_unreliable_time", uncertain),
        ("unavailable_input_and_output", unavailable), ("invalid_input_state", invalid_input),
        ("unsupported_input_state", unsupported)]]
    examples.append(dict(case_id="contradictory_target_score", expected_valid=False, evidence=contradiction))
    return dict(synthetic_only=True, no_model_execution=True, examples=examples)


def run(output_dir):
    output_dir = Path(output_dir).resolve()
    if output_dir != ROOT / "artifacts/phase41" and (ROOT / ".tmp").resolve() not in output_dir.parents:
        raise ValueError("Output must be artifacts/phase41 or a project .tmp child")
    bundle = read_json(ROOT / "configs/exp0/selected_bundle.json")
    audited_files = {}
    for name, item in bundle["files"].items():
        verify(ROOT / item["path"], item["sha256"])
        audited_files[item["path"]] = item["sha256"]
    original = read_json(ROOT / "artifacts/ptbxl_exp0_audit/inspection.json")
    encoder = ROOT / bundle["files"]["encoder"]["path"]
    # Inspect literal opcodes, never unpickle or import sklearn/torch/FastAI.
    literals = [value for op, value, _ in pickletools.genops(encoder.read_bytes())
                if op.name in ("BINUNICODE", "SHORT_BINUNICODE", "UNICODE") and value in CLASSES]
    if literals != list(CLASSES) or original["classes"] != list(CLASSES) or bundle["classes"] != list(CLASSES):
        raise ValueError("Actual encoder literals/config/prior strict inspection disagree")
    if bundle["target_indices"] != {code: value[0] for code, value in TARGETS.items()}:
        raise ValueError("Target mapping differs")
    source_config = read_json(ROOT / "configs/exp0/phase23_source.json")
    for item in source_config["files"].values():
        verify(ROOT / item["path"], item["sha256"])
        audited_files[item["path"]] = item["sha256"]
    implementation = []
    for name, value in IMPLEMENTATION_HASHES.items():
        verify(ROOT / name, value)
        audited_files[name] = value
        implementation.append(dict(path=name, sha256=value))
    registry = read_json(ROOT / "artifacts/ptbxl_exp0_runtime/phase25_execution_manifest.json")["records"]
    registry = {key: dict(value) for key, value in registry.items()}
    single = next(item for item in read_json(ROOT / "artifacts/ptbxl_exp0_runtime/phase23_summary.json")["evidence"]
                  if item["path"].endswith("single_record_inference.json"))
    registry["1"] = dict(report_path=single["path"], report_sha256=single["sha256"])
    evidence = []
    records = []
    for ecg_id, item in sorted(registry.items(), key=lambda pair: int(pair[0])):
        path = ROOT / item["report_path"]
        record = adapt_saved_inference(path.read_bytes(), reference=item["report_path"],
            expected_sha256=item["report_sha256"], bundle=bundle, implementation=implementation)
        if record.record.ecg_id != ecg_id:
            raise ValueError("Saved report registry ECG identity mismatch")
        evidence.append(record)
        input_checks = []
        header_first_line = None
        for input_file in record.record.input_files:
            suffix = Path(input_file.path).suffix
            candidates = [(ROOT / "data/raw" / name / record.record.record_path).with_suffix(suffix)
                          for name in ["ptb-xl", "ptb-xl-phase25"]]
            candidates = [p for p in candidates if p.is_file()]
            if len(candidates) != 1 or candidates[0].name != Path(input_file.path).name:
                raise ValueError("Missing or ambiguous existing input reference")
            verify(candidates[0], input_file.sha256)
            relative = candidates[0].relative_to(ROOT).as_posix()
            audited_files[relative] = input_file.sha256
            input_checks.append(dict(path=relative, sha256=input_file.sha256))
            if suffix == ".hea":
                header_first_line = candidates[0].read_text().splitlines()[0]
        serialized = serialize_ecg_evidence(record)
        if serialized != serialize_ecg_evidence(adapt_saved_inference(path.read_bytes(), reference=item["report_path"],
                expected_sha256=item["report_sha256"], bundle=bundle, implementation=implementation)):
            raise ValueError("Nondeterministic adapter")
        records.append(dict(ecg_id=ecg_id, source_report=item["report_path"], source_sha256=item["report_sha256"],
            evidence_sha256=hashlib.sha256(serialized.encode()).hexdigest(), preserved_scores=71,
            target_scores={t.model_class: t.raw_probability for t in record.approved_targets},
            recording_time_status=record.recording_time.status, signal_quality=record.signal_quality.status,
            input_file_hashes_verified=input_checks, header_first_line=header_first_line,
            header_time_fields_present=len(header_first_line.split()) > 4))
    # Metadata-only audit: no report text, annotations or waveform values are used.
    metadata = ROOT / "data/raw/ptb-xl/ptbxl_database.csv"
    metadata_hash = sha256(metadata)
    if any(r.record.metadata_sha256 != metadata_hash for r in evidence):
        raise ValueError("Current metadata differs from saved inference provenance")
    dates = []
    evidence_by_id = {r.record.ecg_id: r for r in evidence}
    with metadata.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            if row["ecg_id"] in registry:
                if row["filename_lr"] != evidence_by_id[row["ecg_id"]].record.record_path:
                    raise ValueError("Metadata and saved report waveform path differ")
                patient = Decimal(row["patient_id"])
                if not patient.is_finite() or patient != patient.to_integral_value():
                    raise ValueError("Invalid metadata patient identifier")
                dates.append(dict(ecg_id=row["ecg_id"], raw_recording_date=row["recording_date"], source_field="recording_date",
                    usable_timestamp=None, reliability="unassessed", timezone=None,
                    patient_id=str(int(patient)), strat_fold=int(row["strat_fold"]), record_path=row["filename_lr"]))
    if len(dates) != len(registry):
        raise ValueError("Metadata identity lookup incomplete")
    schema = ECGEvidence.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["$id"] = "urn:cardioguard:ecg-evidence:1.0"
    schema["$comment"] = "Structural JSON Schema. Cross-field class order, availability, time/score/provenance invariants additionally require cardioguard.ecg_evidence.validate_ecg_evidence. No clinical validity or authenticity is established."
    examples = synthetic_examples(evidence[0])
    for case in examples["examples"]:
        try:
            validate_ecg_evidence(case["evidence"])
        except ValueError:
            if case["expected_valid"]:
                raise
        else:
            if not case["expected_valid"]:
                raise ValueError("Contradictory example was not rejected")
    result = dict(phase="4.1", model_weights_loaded=False, model_execution=False, downloads=False,
        architecture=bundle["architecture"], official_commit=bundle["official_commit"],
        classes=list(CLASSES), targets={k: dict(index=i, canonical_finding=f) for k, (i, f) in TARGETS.items()},
        actual_artifact_and_source_hashes_verified=audited_files,
        encoder_inspection="Literal pickle opcode order + pinned bytes + prior original strict-loader inspection; no pickle execution", 
        saved_reports_adapted=len(records), original_scores_preserved=len(records)*71, records=records,
        dataset_metadata=dict(path=metadata.relative_to(ROOT).as_posix(), sha256=metadata_hash, recording_dates=dates,
            limitation="Naive source dates lack established timezone/clock assurance; adapter deliberately retains unknown time. Patient/fold/date are not in the saved inference JSON."),
        clinical_validation=False, calibration=False, findings_enabled=False, verification_verdicts_enabled=False,
        adapter_deterministic=True)
    output_dir.mkdir(parents=True, exist_ok=True)
    products = {"ecg_evidence.schema.json": schema, "synthetic_examples.json": examples,
        "adapted_saved_evidence.json": dict(saved_evidence_only=True, new_inference=False, evidence=[r.model_dump(mode="json") for r in evidence]),
        "evidence_source_audit.json": result}
    for name, value in products.items():
        (output_dir / name).write_text(json.dumps(value, indent=2, sort_keys=True, ensure_ascii=True, allow_nan=False), encoding="utf-8")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=ROOT / "artifacts/phase41")
    result = run(parser.parse_args().output_dir)
    print(json.dumps({key: result[key] for key in ["saved_reports_adapted", "original_scores_preserved", "adapter_deterministic", "model_weights_loaded", "model_execution", "clinical_validation"]}, indent=2))
