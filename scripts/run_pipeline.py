"""Explicit local-file pipeline CLI; no server, downloads, inference or association discovery."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from cardioguard.pipeline import loading_failure, run_pipeline
from cardioguard.pipeline_contract import InputTrace, serialize_pipeline_run
from cardioguard.integration_contract import payload_hash


def output_directory(path):
    """No overwrites, including via symlinks/junctions into historical trees."""
    target = Path(path).resolve()
    protected = [ROOT] + [ROOT / name for name in ["src", "scripts", "tests", "test_support", "docs", "configs", "data", "artifacts", ".venv", ".runtime", ".git", ".agents", ".codex"]]
    if target == ROOT or any(target == p.resolve() or p.resolve() in target.parents for p in protected[1:]):
        raise ValueError("Output directory targets protected project/history files; select a new .tmp child or separate output folder")
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise ValueError("Output directory must be new or empty; existing files are never overwritten")
    return target


def read_input(name, path, raw=False):
    reference = Path(path).as_posix()
    raw_bytes = None
    try:
        raw_bytes = Path(path).read_bytes()
        # Direct decode preserves raw CRLF/BOM/codepoints; no universal newline conversion.
        value = raw_bytes.decode("utf-8") if raw else json.loads(raw_bytes.decode("utf-8-sig"))
        if not raw and value is None:
            raise ValueError("JSON null is a rejected payload, not an absent/empty report or evidence")
        digest = hashlib.sha256(value.encode("utf-8")).hexdigest() if raw else payload_hash(value)
        trace = InputTrace(name=name, reference=reference, status="available", hash_kind="utf8_text" if raw else "canonical_json",
                           sha256=digest, note="Explicit file input; JSON hash covers decoded content, raw hash covers exact UTF-8 text")
        return value, trace, None
    except Exception as exc:
        digest = hashlib.sha256(raw_bytes).hexdigest() if raw_bytes is not None else None
        trace = InputTrace(name=name, reference=reference, status="available" if digest is not None else "unavailable",
                           hash_kind="file_bytes" if digest is not None else "unavailable", sha256=digest,
                           note="Input loading failed; only actual file-byte identity is recorded when bytes exist")
        return None, trace, dict(code="input_unavailable" if isinstance(exc, OSError) else "input_rejected",
                                 message=name + ": " + type(exc).__name__ + ": " + str(exc))


def save_result(record, destination):
    result = serialize_pipeline_run(record)
    destination.mkdir(parents=True, exist_ok=True)
    # Exclusive creation also prevents a concurrent writer from being overwritten.
    with (destination / "pipeline_result.json").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(result)
    with (destination / "summary.txt").open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(record.execution_summary + "\n")


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--report-claims", type=Path)
    group.add_argument("--report-text-file", type=Path)
    parser.add_argument("--report-id", help="Required for raw mode; never overrides a structured report")
    parser.add_argument("--parser-schema-version", choices=["1.1", "1.2"], help="Raw mode only; established default is 1.1")
    parser.add_argument("--ecg-evidence", type=Path, required=True)
    parser.add_argument("--association", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--migrate-v11", action="store_true", help="Explicit existing structural migration; time remains unassessed")
    args = parser.parse_args(argv)
    try:
        destination = output_directory(args.output_dir)
        mode = "raw_text" if args.report_text_file is not None else "structured"
        paths = dict(report=args.report_text_file if mode == "raw_text" else args.report_claims, evidence=args.ecg_evidence, association=args.association)
        loaded = {name: read_input(name, path, raw=(mode == "raw_text" and name == "report")) for name, path in paths.items()}
        references = {name: Path(path).as_posix() for name, path in paths.items()}
        request = dict(report_mode=mode, report_id=args.report_id, parser_schema_version=args.parser_schema_version,
                       migrate_v11=args.migrate_v11, references=references)
        errors = [row[2] for row in loaded.values() if row[2] is not None]
        if errors:
            record = loading_failure(request, [loaded[n][1] for n in ["report", "evidence", "association"]], errors)
        else:
            options = dict(request, evidence_payload=loaded["evidence"][0], association_payload=loaded["association"][0])
            options["report_text" if mode == "raw_text" else "report_payload"] = loaded["report"][0]
            record = run_pipeline(**options)
        for stage in record.stages:
            print(stage.stage + ": " + stage.status)
        print(record.execution_summary)
        save_result(record, destination)
        return 0 if record.status == "completed_abstaining" else 2 if record.status == "execution_error" else 1
    except Exception as exc:
        print("Pipeline CLI execution error: " + type(exc).__name__ + ": " + str(exc), file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
