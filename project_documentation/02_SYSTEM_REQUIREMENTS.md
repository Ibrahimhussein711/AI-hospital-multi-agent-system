# 02 · System Requirements

## 1. Functional Requirements
1. **Patient Case Submission**: Accept demographics (`age`, `sex`), `duration`, `symptoms`, `medical_history`, `medications`, `allergies`, `vital_signs`, `lab_results`, `free_text_notes`, and optional diagnostic imaging (`has_imaging`, `imaging_modality`, image file) via JSON (`/api/v1/cases`, `/api/v1/cases/stream`) and multipart form upload (`/api/v1/cases/with-image`).
2. **Parallel Intake Evaluation**: Run `TriageAgent`, `LabAgent`, and `RadiologyAgent` concurrently from initial patient state.
3. **Deterministic Laboratory Classification**: Compare numeric lab values against provided `reference_range` or `DEFAULT_REFERENCE_RANGES` before LLM interpretation.
4. **Image Validation & Vision Analysis**: Reject empty, oversized (`> 10 MB`), unsupported, or MIME-mismatched uploads; resize large images to `896px` max dimension and run multimodal MedGemma (`medgemma:4b`) when enabled.
5. **Clinical Verification & Scoring**: Compute HEART, Wells PE, PERC, YEARS, age-adjusted D-dimer, 2026 AHA PE categories, qSOFA, SIRS, NEWS2, Sepsis-3, and Septic Shock; enforce age boundaries, detect discordance vs. contradiction, and report pathway-conditional missing data.
6. **Governance-Filtered RAG**: Ingest curated `.md`, `.txt`, and `.pdf` documents with `source_register.json` provenance into Qdrant and retrieve `approved` chunks.
7. **Executive Synthesis & SBAR Handoff**: Produce structured `FinalSummary` and `SBARHandoff` outputs with explicit physician-review disclaimers.
8. **Interactive Web Dashboard**: Provide preset clinical cases (including 4 pre-attached X-ray/CT cases), real-time SSE pipeline progress, tabbed results, Knowledge Base browser/uploader, and dark/light theme.

## 2. Non-Functional Requirements
- **Modularity**: Agents are plain Python classes inheriting `BaseAgent`, decoupled from LangGraph (`app/graph/workflow.py`).
- **Reliability & Fault Tolerance**: Retry recoverable agent errors (`max_retries=2` with backoff), fall back gracefully on Groq `429` or Ollama unavailability, and never fabricate missing clinical values.
- **Security**: Optional `X-API-Key` enforcement on all `/api/v1/*` routes except `/api/v1/health`; path-traversal checks on KB document retrieval and uploads; `10 MB` upload caps; per-client sliding-window rate limiting (`60 req/min`, pruned at `2,048` clients).
- **Observability**: Structured logging with per-request `X-Request-Id` propagation and per-agent execution timing (`duration_ms`, `model_used`).
- **Portability**: Docker Compose stack (`medora-frontend`, `medora-app`, `medora-qdrant`) plus local Python `uvicorn` execution and offline `DEMO_MODE=true`.
