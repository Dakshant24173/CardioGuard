# System architecture
```mermaid
flowchart TD
 U[ECG and existing report] --> V[Input validation]
 V --> E[ECG analysis]
 V --> N[Report parsing]
 E --> F[Structured findings with provenance]
 N --> C[Claims with original text]
 F --> A[Evidence alignment]
 C --> A
 A --> R[Supported / contradicted / uncertain]
 R --> X[Error classification]
 X --> H[Provisional priority]
 H --> G[Evidence-grounded explanation]
 G --> W[Web application and export]
```
Only acquisition, input inspection, visualization and contracts exist in Phase 1. Future ECG module consumes ECGInput and emits ECGFindings; parser consumes report text and emits ReportClaims. Alignment joins normalized finding vocabulary while retaining source references. Verification emits Verification per claim, treating missing predictions as unknown. Error detection compares explicit evidence and may represent omissions separately from existing claims. Priority requires documented expert-informed assumptions, not an asserted validated risk score. Explanation renders structured reasons and must never invent evidence. UI orchestrates modules and exports results.

Invalid paths/headers/shapes stop loading; exploration catches individual record failures and records them. Nonfinite samples are reported, never silently imputed. Invalid contracts raise Pydantic validation errors. Future module failures yield explicit unavailable evidence, not negative predictions. Components depend on contracts rather than UI or LLM services.
