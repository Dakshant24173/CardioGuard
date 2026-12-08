"""Read-only Phase 6.1 design/interface audit; writes one fresh .tmp report only.

No UI, dependency installation, waveform access, model loading or inference.
"""
import argparse
import ast
from copy import deepcopy
import hashlib
import importlib
import importlib.metadata
import inspect
import json
from pathlib import Path
import platform
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT))
FOLDER = ROOT / "artifacts/phase61"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads((ROOT / path).read_text(encoding="utf-8"))


def definition(path, symbol):
    tree = ast.parse((ROOT / path).read_text(encoding="utf-8-sig"))
    return next(n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == symbol)


def audit():
    checks = []

    def check(name, action):
        try:
            detail = action()
            checks.append(dict(name=name, passed=True, detail=detail))
        except Exception as exc:
            checks.append(dict(name=name, passed=False, error_type=type(exc).__name__, error=str(exc)))

    def require(condition, message):
        if not condition:
            raise ValueError(message)

    inventory = read("artifacts/phase61/backend_interface_inventory.json")
    architecture = read("artifacts/phase61/application_architecture.json")
    baseline = read("artifacts/phase61/preservation_manifest.json")

    def discover():
        imported = 0
        for item in inventory["interfaces"]:
            node = definition(item["path"], item["symbol"])
            require(node.lineno == item["line"] and ast.unparse(node.args) == item["arguments"], "Definition signature changed: " + item["id"])
            require(sha(ROOT / item["path"]) == item["source_sha256"], "Source bytes changed: " + item["path"])
            if item["verification_method"] == "ast_and_modern_callable_import":
                func = getattr(importlib.import_module(item["module"]), item["symbol"])
                require(callable(func) and inspect.isfunction(func), "Not a callable function")
                imported += 1
        return dict(definitions=len(inventory["interfaces"]), modern_callables=imported,
                    legacy_definitions_static_only=len(inventory["interfaces"]) - imported)

    check("actual_backend_definitions_and_source_hashes", discover)

    def schemas():
        for item in inventory["schemas"]:
            cls = getattr(importlib.import_module(item["module"]), item["model"])
            saved = read(item["path"])
            structural = {k: v for k, v in saved.items() if k not in ("$id", "$schema", "$comment")}
            require(structural == cls.model_json_schema(), "Schema drift: " + item["path"])
            require(sha(ROOT / item["path"]) == item["sha256"], "Schema hash drift")
        return dict(exact_pydantic_schema_snapshots=len(inventory["schemas"]), source_validation_also_required=True,
                    external_json_schema_validator_executed=False)

    check("schema_snapshot_compatibility", schemas)

    def fixture_checks():
        from cardioguard.pipeline import run_pipeline, validate_pipeline_sources
        from cardioguard.review_explanations import explain_sources, audit_review_sources
        from scripts.evaluate_pipeline import case_inputs
        fixtures = read("artifacts/phase44/synthetic_pipeline_examples.json")
        historical = {r["case_id"]: r["pipeline"] for r in read("artifacts/phase44/pipeline_results.json")["results"]}
        selected = [c for c in fixtures["cases"] if c["fault"] is None]
        # Fixed source-order representatives, chosen by declared input/status features, never scores.
        chosen = []
        predicates = [
            lambda c: c["expected_status"] == "completed_abstaining" and c["options"]["report_mode"] == "structured",
            lambda c: c["expected_status"] == "completed_abstaining" and c["options"]["report_mode"] == "raw_text",
            lambda c: c["expected_status"] == "rejected",
            lambda c: c["evidence_fixture"] is None,
            lambda c: c["evidence_fixture"] is not None and fixtures["evidence_fixtures"][c["evidence_fixture"]].get("output_status") == "unavailable" and c["expected_status"] == "completed_abstaining",
        ]
        for predicate in predicates:
            case = next(c for c in selected if predicate(c) and c["case_id"] not in [x["case_id"] for x in chosen])
            chosen.append(case)
        rows = []
        for case in chosen:
            request = case_inputs(fixtures, case)
            before = deepcopy(request)
            run = run_pipeline(**request).model_dump(mode="json")
            require(run == historical[case["case_id"]], "Historical fixture drift")
            validate_pipeline_sources(run, **request)
            sources = dict(pipeline=run, request=request)
            refs = {"pipeline": "synthetic://phase61/" + case["case_id"] + "/pipeline", "request": "synthetic://phase61/" + case["case_id"] + "/request"}
            bundle = explain_sources("pipeline", sources, refs).model_dump(mode="json")
            audit_result = audit_review_sources(bundle, "pipeline", sources, refs)
            require(bundle == explain_sources("pipeline", sources, refs).model_dump(mode="json"), "Non-deterministic explanation")
            require(request == before, "Source mutation")
            require(run["clinical_verdict"] is None and bundle["clinical_verdict"] is None, "Clinical verdict introduced")
            rows.append(dict(case_id=case["case_id"], status=run["status"], explanation_state=audit_result["source_state"], explanations=audit_result["explanations"], unsafe_generated_wording_hits=audit_result["unsafe_generated_wording_hits"]))
        return dict(synthetic_engineering_only=True, cases=rows, new_ecg_inference=False,
                    clinical_metrics=None, source_inputs_unchanged=True)

    check("existing_synthetic_pipeline_to_review_contracts", fixture_checks)

    def runtime_check():
        modern = {}
        for name in inventory["environment"]["modern_packages"]:
            try:
                modern[name] = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                modern[name] = None
        require(modern == inventory["environment"]["modern_packages"], "Modern packages changed")
        require(platform.python_version() == inventory["environment"]["modern_python"], "Modern Python changed")
        # Distribution inspection only: never imports torch/fastai, unpickles files or reads a waveform.
        command = [str(ROOT / ".runtime/exp0/python/python.exe"), "-c",
                   "import json,platform,pkg_resources; print(json.dumps({'python':platform.python_version(),'packages':sorted([{'name':d.project_name,'version':d.version} for d in pkg_resources.working_set],key=lambda d:d['name'].lower())}))"]
        legacy = json.loads(subprocess.run(command, capture_output=True, text=True, check=True, timeout=30).stdout)
        key = lambda x: (x["name"].lower(), x["version"])
        require(sorted(legacy["packages"], key=key) == sorted(baseline["legacy_packages"], key=key), "Legacy package versions changed")
        require(legacy["python"] == "3.7.4", "Legacy Python changed")
        require(not any(name in sys.modules for name in ("torch", "fastai", "streamlit")), "Unexpected expensive/UI runtime import")
        return dict(modern_python=platform.python_version(), modern_packages=modern, legacy_python=legacy["python"],
                    legacy_distribution_versions_checked=len(legacy["packages"]), streamlit_installed=modern["streamlit"] is not None,
                    streamlit_dependency_resolution_tested=False, shared_runtime_compatible=False)

    check("separate_runtime_distribution_compatibility", runtime_check)

    def consistency():
        ids = [i["id"] for i in inventory["interfaces"]]
        require(len(ids) == len(set(ids)), "Duplicate interface IDs")
        require(architecture["status"] == "design_only" and not architecture["ui_implemented"], "Wrong architecture status")
        require(architecture["stack"]["web_framework"] == "Streamlit" and not architecture["stack"]["installed_in_this_phase"], "Unexpected stack installation")
        require(architecture["generic_ecg_upload_inference_available"] is False, "Generic ECG readiness overstated")
        require(len(architecture["sections"]) == 5 and architecture["stop_after"] == "6.1", "Wrong scope")
        require(set(architecture["backend_interface_ids"]) == set(ids), "Inventory/architecture mismatch")
        require(architecture["safety"]["clinical_verdicts_enabled"] is False and architecture["safety"]["automatic_clinical_comparisons"] == 0, "Clinical policy changed")
        require(architecture["planned_first_mode"] == "explicit_saved_evidence_review", "Unsupported first mode")
        docs = architecture["documents"]
        links = 0
        for rel in docs:
            document = ROOT / rel
            require(document.is_file(), "Missing design document")
            for target in re.findall(r"\]\(([^)]+)\)", document.read_text(encoding="utf-8")):
                if target.startswith(("https://", "http://", "#")):
                    continue
                require((document.parent / target.split("#")[0]).resolve().is_file(), "Broken local link: " + target)
                links += 1
        return dict(design_documents=len(docs), local_links_resolved=links, implementation_started=False,
                    proposed_adapters_not_claimed_implemented=True)

    check("architecture_scope_inventory_and_links", consistency)

    def preservation():
        changed = []
        for rel, digest in baseline["sha256"].items():
            require((ROOT / rel).is_file(), "Historical file missing: " + rel)
            if sha(ROOT / rel) != digest:
                changed.append(rel)
        require(set(changed) <= set(baseline["allowed_existing_document_updates"]), "Protected history changed: " + str(changed))
        for rel, digest in baseline["frozen_identities"].items():
            require(sha(ROOT / rel) == digest, "Frozen identity changed: " + rel)
        return dict(captured_files=baseline["file_count"], unchanged=baseline["file_count"] - len(changed),
                    authorized_current_documents_changed=changed, unexpected_changes=[], frozen_identities_verified=len(baseline["frozen_identities"]),
                    phase1_distribution_metadata_files=sum(p.startswith(".venv/") and p.endswith("/METADATA") for p in baseline["sha256"]),
                    scope=baseline["scope"], complete_environment_binary_tree_hashed=False)

    check("historical_files_and_frozen_identities_preserved", preservation)
    return dict(phase="6.1", audit_version="phase61-design-audit-1.0", all_checks_passed=all(c["passed"] for c in checks),
                checks=checks, model_loaded=False, model_inference_executed=False, waveform_downloaded=False,
                ui_built=False, dependency_installation_performed=False, clinical_validation_performed=False,
                inventory_sha256=sha(FOLDER / "backend_interface_inventory.json"), architecture_sha256=sha(FOLDER / "application_architecture.json"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    temporary = (ROOT / ".tmp").resolve()
    if temporary not in output.parents or output.exists():
        parser.error("Choose a new .tmp file; existing or historical files cannot be overwritten")
    result = audit()
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(result, sort_keys=True, indent=2, allow_nan=False) + "\n")
    print(json.dumps(dict(all_checks_passed=result["all_checks_passed"], checks=len(result["checks"]), output=str(output))))
    return 0 if result["all_checks_passed"] else 1


if __name__ == "__main__":
    sys.exit(main())
