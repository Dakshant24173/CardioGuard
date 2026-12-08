"""Opt-in pytest guard: replay verified Phase 2.5 outputs without new inference.

Earlier test and inference implementations stay unchanged. Used for the final
closure suite because its historical Phase 2.4 test otherwise forwards ECG 8.
"""
import json
from pathlib import Path
import subprocess

import pytest

from scripts import audit_expanded_parity as audit

ROOT = Path(__file__).resolve().parents[1]
USAGE_PATH = ROOT / ".tmp/phase25_resume_cache_usage.json"


@pytest.fixture(scope="session", autouse=True)
def phase25_verified_inference_cache(tmp_path_factory):
    manifest = audit.load_manifest()
    selected = {r["filename_lr"]: r for r in manifest["selected_records"]}
    ledger = json.loads(audit.LEDGER.read_text())
    assert ledger["sample_manifest_sha256"] == audit.digest(audit.MANIFEST)
    checksums = audit.historical_checksums()
    basetemp = tmp_path_factory.getbasetemp().resolve()
    original_run = subprocess.run
    usage = dict(cached_record_ids=[], other_inference_record_names=[],
        phase25_inference_rerun=False, network_commands_blocked=True)

    def cached_run(args, *positional, **kwargs):
        if not isinstance(args, (list, tuple)):
            return original_run(args, *positional, **kwargs)
        command = [str(arg) for arg in args]
        if command and Path(command[0]).name.lower() in {"curl", "curl.exe", "wget", "wget.exe"}:
            raise AssertionError("No downloads are allowed during Phase 2.5 closure")
        if not any(Path(part).name == "run_single_record_inference.py" for part in command):
            return original_run(args, *positional, **kwargs)
        relative = command[command.index("--record") + 1] if "--record" in command else "records100/00000/00001_lr"
        if relative not in selected:
            usage["other_inference_record_names"].append(relative)
            return original_run(args, *positional, **kwargs)
        chosen = selected[relative]
        expected_root = (ROOT / chosen["data_root"]).resolve()
        requested_root = Path(command[command.index("--data-root") + 1]).resolve() if "--data-root" in command else audit.ORIGINAL_ROOT.resolve()
        assert requested_root == expected_root
        identity = audit.verify_waveform_pair(chosen, expected_root, checksums)
        metadata = audit.verify_metadata_file(expected_root, manifest["source_sha256"]["data/raw/ptb-xl/ptbxl_database.csv"])
        assert identity["verified"] and metadata["verified"]
        entry = ledger["records"][chosen["ecg_id"]]
        saved = ROOT / entry["report_path"]
        assert saved.is_file() and audit.digest(saved) == entry["report_sha256"]
        report = json.loads(saved.read_text())
        assert report["status"] == "passed" and report["record_id"] == chosen["ecg_id"]
        assert report["input_sha256"] == {Path(f["filename"]).name: f["sha256"] for f in identity["files"]}
        assert report["metadata_sha256"] == metadata["sha256"]
        assert "--report" in command
        destination = Path(command[command.index("--report") + 1]).resolve()
        assert basetemp in destination.parents, "Cached test reports must remain in pytest's temporary directory"
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(saved.read_bytes())
        usage["cached_record_ids"].append(chosen["ecg_id"])
        return subprocess.CompletedProcess(args, 0,
            stdout=json.dumps(dict(status="passed", record_id=chosen["ecg_id"], execution="hash_verified_saved_inference")), stderr="")

    subprocess.run = cached_run
    try:
        yield usage
    finally:
        subprocess.run = original_run
        USAGE_PATH.parent.mkdir(parents=True, exist_ok=True)
        USAGE_PATH.write_text(json.dumps(usage, indent=2), encoding="utf-8")
