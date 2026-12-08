# Phase 1 preprocessing decision
Inspect and plot raw physical signals; never overwrite recordings. No filtering or normalization is enabled. This preserves ST/T morphology and avoids double-processing a future model's inputs.

Phase 2 must choose model-specific settings and validate distortion before enabling baseline correction, bandpass or 50/60 Hz notch filtering. A 50 Hz notch at 100 Hz sampling is at Nyquist and must not be blindly applied. Normalization can erase absolute amplitude; retain a raw-amplitude branch. Reject or flag nonfinite channels; interpolation requires explicit provenance and limits. Any transform returns a copy with settings and source reference.

Closure decision (2026-11-07): the preferred 100 Hz PTB-XL rhythm model requires its saved global training scaler and checkpoint-matched crop aggregation. This is a documented future adapter requirement, not an enabled transform. See feasibility_report.md for exact defaults, artifact gates and fallback differences.
