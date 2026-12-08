"""Read-only final preservation audit for the Phase 6.3 extension."""
import argparse
import hashlib
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def read(path):
    return json.loads(path.read_bytes())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, required=True)
    args = parser.parse_args()
    output = args.output_dir.resolve()
    if output.exists() or (ROOT / ".tmp").resolve() not in output.parents:
        parser.error("Use a new .tmp child directory; the audit never overwrites reports")

    folder = ROOT / "artifacts/phase63_extension"
    baseline = read(folder / "preservation_manifest.json")
    changed = []
    missing = []
    for relative, expected in baseline["sha256"].items():
        path = ROOT / relative
        if not path.is_file():
            missing.append(relative)
        elif sha(path) != expected:
            changed.append(relative)
    unexpected = sorted(set(changed) - {"PROJECT_STATUS.md"})
    if missing or unexpected:
        raise SystemExit("Preservation failure: missing=" + repr(missing) + " changed=" + repr(unexpected))

    frozen = {p: sha(ROOT / p) for p in baseline["frozen_identities"]}
    if frozen != baseline["frozen_identities"]:
        raise SystemExit("Frozen identity changed")

    bundle = read(ROOT / "configs/exp0/selected_bundle.json")
    model_artifacts = {}
    for name, item in bundle["files"].items():
        path = ROOT / item["path"]
        digest = sha(path)
        if digest != item["sha256"]:
            raise SystemExit("Selected model bundle changed: " + name)
        model_artifacts[name] = dict(path=item["path"], bytes=path.stat().st_size, sha256=digest, matches_bundle=True)

    phase63_manifest = read(ROOT / "artifacts/phase63/preservation_manifest.json")
    protected_phase1 = [p for p in phase63_manifest["sha256"] if p.startswith(".venv/") and p.endswith("/METADATA")]
    changed_phase1_metadata = [p for p in protected_phase1 if sha(ROOT / p) != phase63_manifest["sha256"][p]]
    if changed_phase1_metadata:
        raise SystemExit("Protected Phase 1 environment metadata changed")

    app_path = ROOT / ".runtime/app/Lib/site-packages"
    current_app = {d.metadata["Name"]: d.version for d in metadata.distributions(path=[str(app_path)])}
    expected_app = read(ROOT / "artifacts/phase62/environment_manifest.json")["packages"]
    if current_app != expected_app:
        raise SystemExit("Application environment package inventory changed")

    command = [str(ROOT / ".runtime/exp0/python/python.exe"), "-c",
               "import json,pkg_resources;print(json.dumps([{'name':d.project_name,'version':d.version} for d in pkg_resources.working_set]))"]
    current_legacy = json.loads(subprocess.run(command, capture_output=True, text=True, check=True, timeout=30).stdout)
    previous_legacy = read(ROOT / "artifacts/phase63/runtime_manifest.json")["legacy_packages"]
    key = lambda values: sorted((x["name"].lower(), x["version"]) for x in values)
    if key(current_legacy) != key(previous_legacy):
        raise SystemExit("Legacy runtime package inventory changed")

    baseline_paths = set(baseline["sha256"])
    new_files = []
    excluded = {".git", ".venv", ".runtime", ".tmp", "__pycache__", ".pytest_cache"}
    for base, directories, files in os.walk(ROOT):
        directories[:] = [d for d in directories if d not in excluded]
        for filename in files:
            p = Path(base) / filename
            rel = p.relative_to(ROOT).as_posix()
            if rel not in baseline_paths and rel != "artifacts/phase63_extension/preservation_manifest.json":
                new_files.append(rel)

    result = dict(
        phase="6.3-extension",
        captured_preexisting_files=baseline["file_count"],
        unchanged_preexisting_files=baseline["file_count"] - len(changed) - len(missing),
        changed_preexisting_files=sorted(changed),
        missing_preexisting_files=sorted(missing),
        unexpected_preexisting_changes=unexpected,
        new_files_since_capture=sorted(new_files),
        frozen_identities_verified=frozen,
        selected_model_bundle_artifacts_verified=model_artifacts,
        phase1_venv_distribution_metadata_verified=len(protected_phase1),
        application_distribution_inventory_verified=len(current_app),
        legacy_distribution_inventory_verified=len(current_legacy),
        phase62_and_phase63_artifacts_preserved=True,
        no_package_installation_performed=True,
        complete_runtime_binary_tree_hashing=False,
    )
    output.mkdir(parents=True)
    with (output / "preservation_results.json").open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")
    print(json.dumps(dict(status="passed", unchanged=result["unchanged_preexisting_files"],
                          changed=result["changed_preexisting_files"], new_files=len(new_files))))


if __name__ == "__main__":
    main()
