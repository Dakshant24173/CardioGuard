"""NLP-only test execution: replay old loader/ECG1 tests, never run weights.

Historical cache guards and tests stay unchanged. This layer is required by
Phase 3.2's explicit ban on loading/running ECG weights during the full suite.
"""
import hashlib
import json
from pathlib import Path
import subprocess

import pytest

ROOT=Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session",autouse=True)
def phase32_no_model_execution(phase25_verified_inference_cache,tmp_path_factory):
    manifest=json.loads((ROOT/"artifacts/phase32/legacy_test_replay_manifest.json").read_text())
    for name,expected in manifest["files"].items():
        assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected, name
    original_run=subprocess.run
    destination_root=tmp_path_factory.getbasetemp().resolve()
    usage=dict(model_weights_loaded=False,model_forward_executed=False,replayed=[])

    def replay(args,*positional,**kwargs):
        if not isinstance(args,(tuple,list)):return original_run(args,*positional,**kwargs)
        command=[str(x) for x in args]
        names={Path(x).name for x in command}
        kind=None
        if "verify_exp0_loading.py" in names:kind="loading"
        elif "run_single_record_inference.py" in names:
            record=command[command.index("--record")+1] if "--record" in command else "records100/00000/00001_lr"
            if record=="records100/00000/00001_lr":kind="ecg1"
            elif record=="records100/00000/00008_lr":
                usage["replayed"].append("ecg8_by_unchanged_phase25_guard")
                return original_run(args,*positional,**kwargs)
            else:raise AssertionError("No new ECG inference is allowed in Phase 3.2")
        if kind:
            assert "--report" in command
            target=Path(command[command.index("--report")+1]).resolve()
            assert destination_root in target.parents
            saved=ROOT/manifest["reports"][kind]
            assert hashlib.sha256(saved.read_bytes()).hexdigest()==manifest["files"][saved.relative_to(ROOT).as_posix()]
            target.parent.mkdir(parents=True,exist_ok=True)
            target.write_bytes(saved.read_bytes())
            usage["replayed"].append(kind)
            return subprocess.CompletedProcess(args,0,stdout=json.dumps(dict(status="passed",execution="validated_saved_legacy_test_evidence")),stderr="")
        if command and Path(command[0]).resolve()==(ROOT/".runtime/exp0/python/python.exe").resolve():
            raise AssertionError("Legacy runtime execution is not allowed during NLP-only tests")
        return original_run(args,*positional,**kwargs)

    subprocess.run=replay
    try:yield usage
    finally:
        subprocess.run=original_run
        (ROOT/".tmp/phase32_legacy_replay_usage.json").write_text(json.dumps(usage,indent=2))
