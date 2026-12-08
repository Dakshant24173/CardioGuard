# Phase 2.1 — pretrained model artifact audit

Audit date: 2026-11-07. Selected model: `fastai_xresnet1d101`, experiment `exp3` (rhythm), intended CardioGuard dataset PTB-XL 1.0.3 at 100 Hz.

**Verdict: investigation complete; selected artifact verification is BLOCKED. Phase 2.2 must not begin.** The author-linked ZIP is accessible, but its inspected file directory does not contain the selected experiment or its scaler/encoder. No model was substituted, trained, loaded or used for inference.

## 1. Existing project and preservation

Read PROJECT_STATUS.md, research_scope.md, feasibility_report.md, dataset_report.md and phase2_handover.md; inspected the repository inventory. Preserved the Phase 1 package, scripts, tests, dependency declarations, Python environment and raw recordings. Only audit evidence and documentation were added/updated. No waveform download, filtering, normalization or model-runtime installation was performed.

## 2. What the official archive actually contains

The [pinned official README](https://github.com/helme/ecg_ptbxl_benchmarking/blob/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa/README.md) advertises a trained-model/results archive at the [Fraunhofer share](https://datacloud.hhi.fraunhofer.de/s/gLkjQL94d7FXBbS). Python HTTPS failed certificate validation; Windows curl/Schannel accessed it with certificate checking enabled. No insecure TLS bypass was used.

The `/download` endpoint returned `output.zip`, remote size **1,152,089,000 bytes**, last-modified **2023-04-05 05:39:28 GMT**, and byte-range support. Read the ZIP end record, then the full central directory via a 1,447,896-byte range. All **8,810 entries** independently agreed between a structural parser and Python's standard `zipfile` reader. This inspects the entire directory, not every payload. The whole ZIP was not downloaded or hashed.

Its ten model-task folders are:

- `inception_all`, `inception_superdiagnostic`
- `lenet_all`, `lenet_superdiagnostic`
- `lstm_all`, `lstm_superdiagnostic`
- `resnet_all`, `resnet_superdiagnostic`
- `xresnet_all`, `xresnet_superdiagnostic`

The directory includes 20 `.ckpt` files and many audit/interpretability results. There are **zero filename matches** for `exp3`, `rhythm`, `fastai_xresnet1d101`, `standard_scaler`, or `mlb.pkl`. Two actual members were range-recovered and decompressed with ZIP CRC32 and size checks:

- `output/xresnet_all/hparams.yaml` — 163 bytes.
- `output/xresnet_superdiagnostic/hparams.yaml` — 163 bytes.

Both contain finetuning false, binary-cross-entropy-with-logits loss, learning rate 0.001, AdamW and weight decay 0.001. They do not identify exp3, ordered classes, scaler statistics, lead order, crop settings or training IDs. Their YAML Python tags were read as text, not executed. These mismatched configurations are evidence only; their checkpoints were not downloaded.

Full directory: [archive_directory.json](../artifacts/ptbxl_exp3_audit/archive_directory.json). Exact bytes, hashes and retrieval metadata: [model_provenance.md](model_provenance.md) and [manifest.json](../artifacts/ptbxl_exp3_audit/manifest.json).

## 3. Required artifact status

| Required item | Actual finding | Status |
|---|---|---|
| Exact exp3 weights | No identifiable exp3 checkpoint in inspected ZIP or official repository trees | Not recovered |
| Saved training StandardScaler | No matching archive member; official repository bundles an exp0 scaler only | Not recovered for exp3 |
| Saved MultiLabelBinarizer / ordered encoder | No matching archive member; official repository bundles an exp0 encoder only | Not recovered for exp3 |
| Checkpoint-specific experiment configuration | Two recovered YAMLs belong to other named tasks and omit required provenance | Not recovered |
| Crop length / aggregation | Source defaults inspected; no selected checkpoint configuration to corroborate them | Source-verified only |
| Architecture definition | Pinned xresnet1d.py and basic_conv1d.py retained and inspected | Source recovered; not instantiated |
| Training dataset version / IDs / folds | Source acquisition/protocol inspected; no checkpoint run manifest or IDs | Protocol known, actual run unverified |

Expected locations derived from the source layout are `output/exp3/data/standard_scaler.pkl`, `output/exp3/data/mlb.pkl`, and `output/exp3/models/fastai_xresnet1d101/models/fastai_xresnet1d101.pth`. These are **expected paths, not files recovered**.

## 4. Exact ordered class mapping

| Target | Verified output index |
|---|---|
| SR | Unknown — saved exp3 encoder unavailable |
| AFIB | Unknown — saved exp3 encoder unavailable |
| STACH | Unknown — saved exp3 encoder unavailable |
| SBRAD | Unknown — saved exp3 encoder unavailable |

No indices were guessed from alphabetical order, documentation, local label frequencies, exp0, or a newly fitted encoder. Without the actual saved ordered encoder and agreement with the selected output head, none of these positions is verified.

## 5. Preprocessing: source facts versus checkpoint facts

The pinned [author example](https://github.com/helme/ecg_ptbxl_benchmarking/blob/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa/code/Finetuning-Example.ipynb) explicitly specifies 100 Hz, 12 leads, **mV**, and arrays `[N,L,12]`, with PTB-XL normally `L=1000`. The [data utilities](https://github.com/helme/ecg_ptbxl_benchmarking/blob/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa/code/utils/utils.py) load the physical WFDB arrays through `wfdb.rdsamp` and do not reorder channels. The six local PTB-XL samples have `I, II, III, AVR, AVL, AVF, V1, V2, V3, V4, V5, V6` order. Thus the source route preserves header order; an explicit selected-checkpoint lead manifest is unavailable. Never assume aVR/aVL order from a generic schema.

The utility fits **one global StandardScaler** on `np.vstack(X_train).flatten()[:, None]` and applies it to flattened samples before restoring shape. It is not per-lead or per-record normalization. The saved exp3 scaler must be reused. Its mean, variance, scale and serialization version remain unknown; neither a small-sample replacement nor the exp0 scaler was created or used. No extra notch/bandpass/baseline filter appears in this selected source preprocessing path.

Pinned [fastai wrapper](https://github.com/helme/ecg_ptbxl_benchmarking/blob/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa/code/models/fastai_model.py), [model config](https://github.com/helme/ecg_ptbxl_benchmarking/blob/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa/code/configs/fastai_configs.py) and [crop dataset](https://github.com/helme/ecg_ptbxl_benchmarking/blob/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa/code/models/timeseries_utils.py) establish the following default configuration:

| Setting | Source-derived value | Checkpoint confirmation |
|---|---|---|
| Sampling frequency | 100 Hz experiment default | Missing |
| Full input record | Usually 1000 time samples x 12 physical leads | Input route established; no model load |
| Model crop | 2.5 s = 250 samples; float32 `(B,12,250)` after ToTensor transpose | Missing |
| Training crop | `chunkify_train=False`: random 250-sample crop from full record | Missing |
| Evaluation crop | `chunkify_valid=True`, length 250, stride 125: 50% overlap | Missing |
| Ten-second evaluation windows | Starts 0,125,250,375,500,625,750; seven full windows; incomplete tail discarded | Arithmetic from source, not inference execution |
| Aggregation | Per-output maximum over crops by default; mean only if configured | Missing |
| Head/loss | Multi-label binary-cross-entropy-with-logits route; no forced one-class decision | No output-head artifact |

The xresnet1d101 definition uses bottleneck expansion 4 and block counts `[3,4,23,3]`. Source config supplies an empty parameter dictionary for this model, inheriting wrapper defaults. Current source is not proof that a historical checkpoint used identical settings. Do not treat the above as verified weight metadata.

## 6. Training provenance

The [source experiment](https://github.com/helme/ecg_ptbxl_benchmarking/blob/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa/code/experiments/scp_experiment.py) uses strat_fold <=8 for training, 9 for validation, 10 for testing; the [run definitions](https://github.com/helme/ecg_ptbxl_benchmarking/blob/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa/code/reproduce_results.py) associate exp3 with the rhythm task. The pinned [acquisition script](https://github.com/helme/ecg_ptbxl_benchmarking/blob/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa/get_datasets.sh) explicitly downloads **PTB-XL 1.0.1**, and the example notebook also links 1.0.1. Therefore the selected model cannot be described as verified training on 1.0.3. Our project uses 1.0.3; that is separate from unknown checkpoint training provenance.

No selected checkpoint IDs, training data hashes or run manifest were recovered. Confirm actual version, patient/ECG IDs, exclusions and duplicate handling before claiming an independent held-out evaluation. Code defaults alone cannot establish historical training-set membership.

## 7. Runtime and licensing

The pinned [environment file](https://github.com/helme/ecg_ptbxl_benchmarking/blob/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa/ecg_env.yml) declares:

| Dependency | Declared reference version |
|---|---|
| Python | 3.8.6 |
| PyTorch / torchvision | 1.4.0 / 0.5.0 |
| fastai / fastprogress | 1.0.61 / 1.0.0 |
| NumPy / SciPy | 1.19.4 / 1.5.3 |
| pandas / scikit-learn | 1.1.4 / 0.23.2 |
| WFDB / matplotlib | 3.1.1 / 3.3.2 |
| CUDA toolkit in published environment | 10.0.130 |

These are declared historical dependencies, **not a tested compatible runtime for the missing checkpoint**. The YAML includes Linux-specific packages. A future isolated Linux/WSL reproduction investigation may be appropriate, but no new runtime was implemented and no Windows/Python 3.14 inference compatibility is asserted. Pickle/scaler serialization and model state loading still need validation after artifact recovery.

The retained [repository LICENSE](https://github.com/helme/ecg_ptbxl_benchmarking/blob/cdbf4e66d7e57d9b6a2657b6024716212b8d0afa/LICENSE) declares GPL version 3. No separate terms for the missing exp3 weights were recovered. No LICENSE/README-named member appears in the current archive directory; this does not establish weight usage rights. Dataset terms and repository code terms do not independently settle a separate weight artifact's terms. Code was retained only as an attributed reference snapshot and was not integrated into the CardioGuard package.

## 8. Legitimate alternate-source investigation

- Official master tree: only exp0 model/scaler/encoder example artifacts, not exp3.
- Five other official branch trees/READMEs: no exp3/rhythm artifacts; same current share link.
- Official releases and tags: empty at inspection time.
- Author README history and example notebook supply historical share `NCjYws3mamLrkKq`. Both `/nextcloud/s/NCjYws3mamLrkKq` and `/s/NCjYws3mamLrkKq` returned HTTP 404. The old `/nextcloud/s/gLkjQL94d7FXBbS` form also returned 404.
- Official maintainer comments on issues 1, 10 and 36 describe the exp0 example or refer back to the README; no exp3 replacement URL was found there. Issue 49 reports archive-content concerns and had no comments when inspected; this third-party report was not used as proof of our archive findings.
- Targeted discovery searches found no verifiable alternative author-published exp3 archive. This is a bounded search, not proof that no private/offline copy exists. No unverified third-party model was substituted and no contact message was sent.

Evidence is retained in the source API snapshots, alternative_checks.json and branch_artifact_checks.json.

## 9. Validation and stop condition

Existing suite: **7 passed, 5 upstream WFDB/pandas deprecation warnings, 5.43 seconds**. The ZIP directory was independently parsed, extracted YAML sizes/CRCs checked, and recovered files SHA-256 hashed. No selected binary was executed or deserialized. No source/raw/dependency changes were made.

To unblock, obtain the author-provided exp3 checkpoint with its matching scaler, ordered encoder, exact configuration, training provenance and usage terms. Re-run artifact identity/class/scaler checks before any adapter work. A user-provided complete author artifact bundle can also be audited. Existing exp0/all-label weights are a different selection and require a separate explicit decision.

**Phase 2.1 artifact gate: NOT PASSED. Phase 2.1 audit deliverables: COMPLETE with a documented blocker. Stop here; Phase 2.2 is neither started nor authorized.**
