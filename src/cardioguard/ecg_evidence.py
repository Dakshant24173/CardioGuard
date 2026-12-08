"""Versioned ECG score evidence, separate from claims and verification verdicts.

This module validates metadata only. It imports no ECG runtime and interprets no
model score as a diagnosis, thresholded decision or calibrated confidence.
"""
from datetime import datetime
import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

Text = Annotated[str, Field(min_length=1, pattern=r"\S")]
SHA256 = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
CanonicalFinding = Literal[
    "sinus_rhythm", "atrial_fibrillation", "sinus_tachycardia", "sinus_bradycardia"
]
CLASSES = (
    "1AVB", "2AVB", "3AVB", "ABQRS", "AFIB", "AFLT", "ALMI", "AMI", "ANEUR",
    "ASMI", "BIGU", "CLBBB", "CRBBB", "DIG", "EL", "HVOLT", "ILBBB", "ILMI",
    "IMI", "INJAL", "INJAS", "INJIL", "INJIN", "INJLA", "INVT", "IPLMI",
    "IPMI", "IRBBB", "ISCAL", "ISCAN", "ISCAS", "ISCIL", "ISCIN", "ISCLA",
    "ISC_", "IVCD", "LAFB", "LAO/LAE", "LMI", "LNGQT", "LOWT", "LPFB",
    "LPR", "LVH", "LVOLT", "NDT", "NORM", "NST_", "NT_", "PAC", "PACE",
    "PMI", "PRC(S)", "PSVT", "PVC", "QWAVE", "RAO/RAE", "RVH", "SARRH",
    "SBRAD", "SEHYP", "SR", "STACH", "STD_", "STE_", "SVARR", "SVTAC",
    "TAB_", "TRIGU", "VCLVH", "WPW",
)
TARGETS = {
    "AFIB": (4, "atrial_fibrillation"),
    "SBRAD": (59, "sinus_bradycardia"),
    "SR": (61, "sinus_rhythm"),
    "STACH": (62, "sinus_tachycardia"),
}
LEADS = ["I", "II", "III", "AVR", "AVL", "AVF", "V1", "V2", "V3", "V4", "V5", "V6"]
COMMIT = "903cadc903772b7800fa17f1556c6a320de45fd3"
ARTIFACT_HASHES = {
    "weights": "ca52f8c81308d9fb07ccbfca2a0f53db9007e8fb5c5de3c28b382d05d6c087cb",
    "scaler": "3c5273f9b2375fcb8605382219b9f8b823d2cbb22334dccc6d3bc870b7f9173d",
    "encoder": "d7d209e072c4c09500a53f6d86b7671f73fc3a11a639153dec7bfefd3037a25b",
}
IMPLEMENTATION_HASHES = {
    "src/cardioguard/preprocessing.py": "d78819be0213cea490396071331e0fd495d9ae10da6e2a11ae86e6fd0dc11cdc",
    "src/cardioguard/ecg_inference.py": "d78c4ada084235969c367ad225f2fc16e36c09d5b64169481265f2137190c54b",
    "scripts/run_single_record_inference.py": "6628a10256fed9cfa0cf7cc962f8743404b143400b5353fecc1eefa1449884af",
}
RUNTIME_PACKAGES = {
    "torch": "1.2.0+cpu", "fastai": "1.0.59", "scikit-learn": "0.21.3",
    "numpy": "1.17.2", "scipy": "1.3.1", "pandas": "0.25.2",
    "matplotlib": "3.1.1", "wfdb": "2.2.1", "pip": "24.0",
}
LIMITATIONS = [
    "numerical_reproduction_only", "uncalibrated_scores", "signal_quality_unassessed",
    "temporal_applicability_unassessed", "clinical_validity_unassessed",
    "four_finding_scope_only", "short_recording", "no_verification_verdict",
]


class EvidenceContract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)


class FileReference(EvidenceContract):
    path: Text
    sha256: SHA256


class ModelIdentity(EvidenceContract):
    architecture: Literal["fastai_xresnet1d101"]
    experiment: Literal["exp0"]
    official_commit: Literal[COMMIT]
    output_dimension: Literal[71]
    weights: FileReference
    scaler: FileReference
    encoder: FileReference
    identity_basis: Literal["pinned_bundle_and_saved_report_hashes"]

    @model_validator(mode="after")
    def exact_artifacts(self):
        for name, expected in ARTIFACT_HASHES.items():
            if getattr(self, name).sha256 != expected:
                raise ValueError("Evidence uses a different selected artifact: " + name)
        return self


class RecordIdentity(EvidenceContract):
    ecg_id: Text
    dataset: Text | None
    dataset_release: Text | None
    record_path: Text | None
    patient_id: Text | None
    strat_fold: int | None = Field(ge=1, le=10)
    input_files: list[FileReference]
    metadata_sha256: SHA256 | None


class SignalMetadata(EvidenceContract):
    sample_count: int | None = Field(ge=0)
    lead_count: int | None = Field(ge=0)
    sampling_frequency_hz: float | None = Field(gt=0)
    duration_seconds: float | None = Field(gt=0)
    lead_order: list[Text] | None
    units: list[Text] | None
    dtype: Text | None
    nan_values: int | None = Field(ge=0)
    infinite_values: int | None = Field(ge=0)
    missing_values: int | None = Field(ge=0)

    @model_validator(mode="after")
    def consistent_dimensions(self):
        if self.lead_order is not None and self.lead_count is not None:
            if len(self.lead_order) != self.lead_count or len(set(self.lead_order)) != self.lead_count:
                raise ValueError("Contradictory lead count/order")
        if self.units is not None and self.lead_count is not None and len(self.units) != self.lead_count:
            raise ValueError("Contradictory unit count")
        if None not in (self.sample_count, self.sampling_frequency_hz, self.duration_seconds):
            if abs(self.sample_count / self.sampling_frequency_hz - self.duration_seconds) > 1e-9:
                raise ValueError("Contradictory sample duration")
        return self


class InputValidation(EvidenceContract):
    status: Literal["valid", "invalid", "unsupported", "unavailable"]
    basis: Text
    reasons: list[Text]

    @model_validator(mode="after")
    def explicit_reason(self):
        if (self.status == "valid") != (not self.reasons):
            raise ValueError("Nonvalid input requires reasons; valid input must have no rejection reasons")
        return self


class Unassessed(EvidenceContract):
    status: Literal["unassessed"]
    reason: Text


class RecordingTime(EvidenceContract):
    status: Literal["unknown", "unreliable", "available"]
    raw_value: Text | None
    timestamp: Text | None
    source: FileReference | None
    source_field: Text | None
    assurance: Literal["unassessed", "source_attested"]
    interval_start: Text | None
    interval_end: Text | None
    reason: Text

    @model_validator(mode="after")
    def explicit_time_provenance(self):
        if self.status == "unknown":
            if any(x is not None for x in [self.raw_value, self.timestamp, self.source, self.source_field, self.interval_start, self.interval_end]):
                raise ValueError("Unknown time cannot invent timestamp/source/interval")
        else:
            if self.source is None or self.source_field is None or self.raw_value is None:
                raise ValueError("Reported time requires a source and raw value")
        if self.status != "available":
            if self.assurance != "unassessed" or any(x is not None for x in [self.timestamp, self.interval_start, self.interval_end]):
                raise ValueError("Unreliable/unknown time must have no usable timestamp or interval")
        else:
            if self.assurance != "source_attested" or self.timestamp is None:
                raise ValueError("Available time requires explicit source attestation")
            value = datetime.fromisoformat(self.timestamp)
            if value.utcoffset() is None:
                raise ValueError("Usable timestamp requires an explicit UTC offset")
            if (self.interval_start is None) != (self.interval_end is None):
                raise ValueError("Interval boundaries must be supplied together")
            if self.interval_start is not None:
                start, end = map(datetime.fromisoformat, [self.interval_start, self.interval_end])
                if start.utcoffset() is None or end.utcoffset() is None or start != value or end <= start:
                    raise ValueError("Invalid recording interval")
        return self


class ModelScore(EvidenceContract):
    class_index: int = Field(ge=0, lt=71)
    model_class: Text
    canonical_finding: CanonicalFinding | None
    raw_probability: float = Field(ge=0, le=1)


class TargetScore(EvidenceContract):
    class_index: int = Field(ge=0, lt=71)
    model_class: Literal["SR", "AFIB", "STACH", "SBRAD"]
    canonical_finding: CanonicalFinding
    raw_probability: float | None = Field(ge=0, le=1)


class SavedInput(EvidenceContract):
    shape: list[int]
    dtype: Text
    sampling_frequency: float
    lead_names: list[Text]
    units: list[Text]
    samples: int
    lead_count: int
    duration_seconds: float
    nan_values: int
    infinite_values: int
    missing_values: int


class PreprocessingProvenance(EvidenceContract):
    input: SavedInput
    crop_starts: list[int]
    crop_ends: list[int]
    crop_count: Literal[7]
    crop_samples: Literal[250]
    stride_samples: Literal[125]
    model_input_shape: list[int]
    model_input_dtype: Literal["float32"]
    normalization: Literal["saved_original_global_standard_scaler"]
    cast_order: Literal["scaler transform at physical input precision, then float32"]
    filters: list[str]
    lead_reordering: Literal[False]
    resampling: Literal[False]
    unit_conversion: Literal[False]
    aggregation: Literal["maximum of per-crop sigmoid probabilities"]

    @model_validator(mode="after")
    def frozen_pipeline(self):
        if self.crop_starts != list(range(0, 751, 125)) or self.crop_ends != list(range(250, 1001, 125)):
            raise ValueError("Changed crop extraction")
        if self.model_input_shape != [7, 12, 250] or self.filters:
            raise ValueError("Changed preprocessing dimensions or filters")
        return self


class InferenceProvenance(EvidenceContract):
    source_report: FileReference
    implementation: list[FileReference] = Field(min_length=3)
    runtime_python: Literal["3.7.4"]
    runtime_packages: dict[Text, Text]
    evaluation_mode: Literal[True]
    gradient_tracking: Literal[False]
    strict_loading: Literal[True]
    aggregation: Literal["classwise maximum of sigmoid probabilities after crop forward passes"]
    score_semantics: Literal["uncalibrated_multilabel_sigmoid_crop_max"]
    model_execution_in_adapter: Literal[False]

    @model_validator(mode="after")
    def pinned_source_runtime(self):
        references = {item.path: item.sha256 for item in self.implementation}
        if references != IMPLEMENTATION_HASHES or len(references) != len(self.implementation):
            raise ValueError("Inference implementation provenance differs from audited source")
        if self.runtime_packages != RUNTIME_PACKAGES:
            raise ValueError("Inference runtime differs from audited saved reports")
        return self


class ECGEvidence(EvidenceContract):
    contract_type: Literal["cardioguard.ecg_evidence"]
    schema_version: Literal["1.0"]
    evidence_id: Text
    evidence_origin: Literal["saved_inference", "synthetic_example", "input_state"]
    record: RecordIdentity
    model: ModelIdentity
    signal: SignalMetadata
    input_validation: InputValidation
    output_status: Literal["available", "unavailable"]
    output_unavailable_reason: Text | None
    scores: list[ModelScore]
    approved_targets: list[TargetScore]
    preprocessing: PreprocessingProvenance | None
    inference: InferenceProvenance | None
    recording_time: RecordingTime
    signal_quality: Unassessed
    temporal_applicability: Unassessed
    calibration: Unassessed
    clinical_diagnostic_validity: Unassessed
    limitations: list[Text]

    @model_validator(mode="after")
    def consistent_evidence(self):
        if not set(LIMITATIONS).issubset(self.limitations) or len(set(self.limitations)) != len(self.limitations):
            raise ValueError("Required limitations missing or duplicated")
        if [t.model_class for t in self.approved_targets] != list(TARGETS):
            raise ValueError("All four targets in declared order are required")
        for target in self.approved_targets:
            if (target.class_index, target.canonical_finding) != TARGETS[target.model_class]:
                raise ValueError("Incorrect target class mapping")
        if self.input_validation.status == "valid":
            s = self.signal
            if (s.sample_count, s.lead_count, s.sampling_frequency_hz, s.duration_seconds) != (1000, 12, 100, 10):
                raise ValueError("Valid exp0 input requires 1000 x 12 at 100 Hz / ten seconds")
            if s.lead_order != LEADS or s.units != ["mV"] * 12 or s.dtype not in ("float32", "float64"):
                raise ValueError("Unsupported exp0 leads, units or dtype")
            if (s.nan_values, s.infinite_values, s.missing_values) != (0, 0, 0):
                raise ValueError("Valid input requires zero nonfinite/missing values")
        if self.output_status == "available":
            if self.input_validation.status != "valid" or self.preprocessing is None or self.inference is None or self.output_unavailable_reason is not None:
                raise ValueError("Available output requires valid input and full provenance")
            if self.evidence_origin == "input_state":
                raise ValueError("Input-only state cannot assert model output")
            files = self.record.input_files
            if len(files) != 2 or len({f.path for f in files}) != 2 or {f.path.rsplit('.', 1)[-1] for f in files} != {"hea", "dat"}:
                raise ValueError("Available saved output requires both original input file references")
            if self.record.record_path is None or self.record.metadata_sha256 is None:
                raise ValueError("Available saved output requires source record path and metadata hash")
            if len(self.scores) != 71:
                raise ValueError("All 71 original scores are required")
            for index, score in enumerate(self.scores):
                expected_finding = TARGETS.get(CLASSES[index], (index, None))[1]
                if (score.class_index, score.model_class, score.canonical_finding) != (index, CLASSES[index], expected_finding):
                    raise ValueError("Original output order or canonical scope changed")
            for target in self.approved_targets:
                if target.raw_probability != self.scores[target.class_index].raw_probability:
                    raise ValueError("Target probability differs from original output")
            original = self.preprocessing.input
            expected = dict(shape=[self.signal.sample_count, self.signal.lead_count], dtype=self.signal.dtype,
                sampling_frequency=self.signal.sampling_frequency_hz, lead_names=self.signal.lead_order,
                units=self.signal.units, samples=self.signal.sample_count, lead_count=self.signal.lead_count,
                duration_seconds=self.signal.duration_seconds, nan_values=self.signal.nan_values,
                infinite_values=self.signal.infinite_values, missing_values=self.signal.missing_values)
            if original.model_dump() != expected:
                raise ValueError("Preprocessing input provenance differs from evidence signal")
        elif self.scores or any(t.raw_probability is not None for t in self.approved_targets) or self.preprocessing is not None or self.inference is not None or self.output_unavailable_reason is None:
            raise ValueError("Unavailable output requires null target scores, reason and no inference/preprocessing")
        if self.output_status == "unavailable" and self.evidence_origin == "saved_inference":
            raise ValueError("Unavailable output must be an input-state record or an explicit synthetic example")
        if self.recording_time.interval_start is not None:
            start, end = map(datetime.fromisoformat, [self.recording_time.interval_start, self.recording_time.interval_end])
            if self.signal.duration_seconds is None or abs((end - start).total_seconds() - self.signal.duration_seconds) > 1e-9:
                raise ValueError("Recording interval differs from signal duration")
        return self


def validate_ecg_evidence(payload: dict) -> ECGEvidence:
    """Validate structure and cross-field invariants; no clinical interpretation."""
    return ECGEvidence.model_validate(payload)


def serialize_ecg_evidence(evidence: ECGEvidence) -> str:
    """Stable serialization, revalidated even if an object was mutated by a caller."""
    validated = validate_ecg_evidence(evidence.model_dump())
    return json.dumps(validated.model_dump(mode="json"), sort_keys=True, ensure_ascii=True, allow_nan=False, indent=2)
