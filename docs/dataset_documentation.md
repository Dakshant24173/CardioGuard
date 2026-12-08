# Dataset provenance and interpretation
Source of truth: https://physionet.org/content/ptb-xl/1.0.3/ (accessed 2026-11-07). Public open access; no login needed for these files. Follow the linked CC BY 4.0 license and cite Wagner et al. and dataset DOI 10.13026/kfzx-aw45. Manual fallback: download the metadata and waveform .hea/.dat pairs from that page, preserving records100/records500 paths beneath data/raw/ptb-xl.

The version page describes 21,799 ten-second records from 18,869 patients; the closure audit independently confirmed these counts in local metadata; see dataset_report.md. Older 21,837 counts must not be substituted. Published representations are 100 and 500 Hz; actual header rates, lead order, units and shapes are used by the loader. Never impose the illustrative lead ordering in the brief.

The metadata CSV provides ecg_id, patient_id, scp_codes (string dictionary parsed with literal_eval), filename_lr/hr and strat_fold. Exploration exports actual column names/types and missing counts. age includes privacy-shifted extreme values; dates are shifted; sex is dataset encoding, not an inferred identity. Report strings are not guaranteed English or pristine clinical truth. scp_statements.csv maps SCP codes to diagnostic/form/rhythm groups and diagnostic classes. Multiple labels coexist. Label dictionary values are annotation likelihoods, not model probabilities; zero values must not silently delete labels.

Use official patient-level folds: 1–8 training, 9 validation, 10 testing. Audit patient fold conflicts before splitting. Do not randomly split records. Do not publish individual metadata or send patient records to external LLM APIs.

Missing waveform headers count both representations; a sample download will deliberately leave most absent. Existing header with missing/corrupt data is captured as an error. Local audits cannot establish quality of undownloaded signals.
