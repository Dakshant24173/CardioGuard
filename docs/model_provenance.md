# Model provenance — Phase 2.1

Audit date: 2026-11-07. Requested identity: exp3 / fastai_xresnet1d101 / 100 Hz. **No selected model weights, scaler or encoder were recovered.** This is evidence provenance, not certification of a usable checkpoint. See [model_artifact_audit.md](model_artifact_audit.md).

## Repository identity

- Repository: [helme/ecg_ptbxl_benchmarking](https://github.com/helme/ecg_ptbxl_benchmarking).
- Inspected master commit: `cdbf4e66d7e57d9b6a2657b6024716212b8d0afa` ([commit](https://github.com/helme/ecg_ptbxl_benchmarking/commit/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa)).
- Pinned source URL pattern: `https://raw.githubusercontent.com/helme/ecg_ptbxl_benchmarking/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa/<path>`.
- Raw downloaded source/API responses and derived directory evidence are retained under `artifacts/ptbxl_exp3_audit/`; none was imported or executed.
- [manifest.json](../artifacts/ptbxl_exp3_audit/manifest.json) lists **every one of the 36 retained evidence files**, exact byte sizes, SHA-256 digests and source URLs where applicable. Derived reports have no independent remote source URL. The manifest does not hash itself.

## Archive identity and retrieval

| Property | Observation |
|---|---|
| Original author-linked URL | https://datacloud.hhi.fraunhofer.de/s/gLkjQL94d7FXBbS |
| Requested download URL | https://datacloud.hhi.fraunhofer.de/s/gLkjQL94d7FXBbS/download |
| Reported filename | output.zip |
| Reported full size | 1,152,089,000 bytes |
| Last-modified header | Wed, 05 Apr 2023 05:39:28 GMT |
| ETag | 3f6513fe6907f151d98da7f5e2c16d8e; not treated as a cryptographic file digest |
| HTTP behavior | Download redirected; final response supported 206 byte ranges |
| Central-directory byte range retained | 1,150,641,104 through 1,152,088,999 inclusive |
| Directory size / retained range size | 1,447,874 / 1,447,896 bytes, including 22-byte ZIP end record |
| Directory entries checked | 8,810; non-ZIP64, single-disk end record |
| Full archive SHA-256 | **Unknown: full archive not downloaded** |
| Actual exp3 weights SHA-256 | **Unknown: selected checkpoint not recovered** |
| Exp3 scaler / encoder SHA-256 | **Unknown: not recovered** |

The initial suffix probe fetched 65,536 bytes, followed by the full directory range and two small member ranges. The complete 1.15 GB archive was not transferred. [Sanitized response metadata](../artifacts/ptbxl_exp3_audit/archive_response_metadata.txt) preserves sizes/ranges/ETag/redirect details without session cookies. [Directory listing](../artifacts/ptbxl_exp3_audit/archive_directory.json) records each member's path, compressed/uncompressed size, method, local-header offset, flags and CRC32. CRC32 is an integrity check, not proof of authorship.

## Key recovered evidence hashes

| Retained relative filename | Bytes | SHA-256 |
|---|---:|---|
| archive_central_range.bin | 1447896 | `72b8897ffab266365ecffa052d0569214e5d765a5cbe7e6ecf8ffc1cef2395b4` |
| linked_archive/output/xresnet_all/hparams.yaml | 163 | `e171f5fb0951e25e0301878cc6b533e2cc0b959e003a5c34676b1074a9483998` |
| linked_archive/output/xresnet_superdiagnostic/hparams.yaml | 163 | `e171f5fb0951e25e0301878cc6b533e2cc0b959e003a5c34676b1074a9483998` |
| source/code/models/xresnet1d.py | 9349 | `74d2969f51070deddb281d77f04a8c0ba5075faffbf89e77bbb385333594a2a1` |
| source/ecg_env.yml | 5360 | `ae7b4c61bb3b5a691d6a15e0fac4709b53c631863054494a17e6a09c324699b6` |
| source/LICENSE | 35083 | `e6578626d3157e87fe844beb4ac72eb7703b075a6d9cbfaf968a61cade89d803` |

The two hparams files have identical content but distinct member paths and local-header offsets. Each was decompressed from the current linked ZIP and checked against its directory size and CRC. They belong to all/superdiagnostic tasks, not exp3. No `.ckpt` payload from this archive was recovered. No pickle, PyTorch checkpoint or YAML Python constructor was executed.

Additional retained files include the source README, experiment/run/model configurations, data/scaler code, crop/aggregation code, architecture helpers, author example notebook, historical READMEs, repository tree/commit metadata, release/tag/branch checks and relevant issue comments. Full filenames, sizes, hashes and retrieval URLs are in the manifest.

## Training and licensing provenance

Declared source route: PTB-XL **1.0.1** acquisition script; train folds 1–8, validation 9, test 10. Our dataset is 1.0.3. Exact selected-checkpoint dataset version, IDs, run date, training-source commit and preprocessing statistics are unknown. A source snapshot commit is not a verified historical training commit. The archive's Last-Modified time is not a verified model training date.

The repository LICENSE identifies GPL-3.0 code. No separate exp3 checkpoint terms were inspected. Public availability of an unrelated archive or the exp0 example does not verify exp3 usage rights. PTB-XL dataset licensing is separate. No CardioGuard project license was assigned or changed by this audit.

Runtime evidence is the pinned ecg_env.yml, including Python 3.8.6 / PyTorch 1.4.0 / fastai 1.0.61. No runtime or checkpoint compatibility was tested. Existing Phase 1 dependencies remain unchanged.

## Recheck retained evidence locally (PowerShell)

From the repository root:

```powershell
$manifest = Get-Content -Raw artifacts\ptbxl_exp3_audit\manifest.json | ConvertFrom-Json
foreach ($entry in $manifest.files) {
    $filePath = Join-Path 'artifacts\ptbxl_exp3_audit' $entry.path
    $actualHash = (Get-FileHash -LiteralPath $filePath -Algorithm SHA256).Hash.ToLowerInvariant()
    if ($actualHash -ne $entry.sha256) { throw "Hash mismatch: $filePath" }
}
```

Do not compute or publish a full-ZIP digest from the partial directory bytes. Mutable public URLs may later change; compare the saved directory hash, HTTP metadata and actual required artifact set on a future attempt.
