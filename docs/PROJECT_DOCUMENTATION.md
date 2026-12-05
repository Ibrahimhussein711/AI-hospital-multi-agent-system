# Medora · Project Documentation

## 1. Executive Overview
**Medora** is a multi-agent clinical decision-support (CDS) prototype built with **FastAPI**, **LangGraph**, **Pydantic v2**, **Qdrant**, **Groq**, **Ollama (MedGemma Vision)**, and a **React + Vite + Tailwind CSS** frontend.

It accepts structured and unstructured patient intake data (demographics, symptoms, vitals, laboratory results, clinical notes, and optional diagnostic imaging) and orchestrates six specialized agents plus a deterministic clinical verification engine to produce:
- **Triage Urgency & Red Flags** (`emergency`, `urgent`, `non_urgent`)
- **Deterministic Lab Classification** (reference-range comparison prior to LLM interpretation)
- **Radiology Review** (image validation + Ollama `medgemma:4b` multimodal pixel analysis when enabled, with metadata-only fallback)
- **Cross-Modal Clinical Reasoning & Deterministic Risk Scores** (HEART, Wells PE, PERC, YEARS, Age-Adjusted D-Dimer, 2026 AHA/ACC PE Categories, qSOFA, SIRS, NEWS2, Sepsis-3, Septic Shock, Age Boundary Checker, Discordance Detector, Missing Data Engine)
- **Governance-Filtered Medical RAG** (Qdrant vector retrieval with `source_register.json` provenance)
- **Executive Clinician Summary & SBAR Handoff** (with explicit clinician-review disclaimer and no autonomous diagnosis)

---

## 2. Repository Structure
| Path | Responsibility |
| --- | --- |
| `app/main.py` | FastAPI application factory, CORS, request-ID & rate-limit middleware, static frontend/assets/samples serving, startup KB auto-ingestion |
| `app/config.py` | `pydantic-settings` configuration (`DEMO_MODE`, `MEDGEMMA_BACKEND`, `GROQ_*`, `OLLAMA_*`, `QDRANT_*`, `API_KEY`, timeouts) |
| `app/api/` | `routes.py` (`/health`, `/cases`, `/cases/with-image`, `/cases/stream`, `/knowledge-base/documents*`), `schemas.py`, `deps.py` |
| `app/graph/` | `workflow.py` (`ClinicalWorkflow` LangGraph `StateGraph`) and `state.py` |
| `app/agents/` | Six plain-Python agents (`triage`, `lab`, `radiology`, `clinical_reasoning`, `medical_rag`, `final`) inheriting `BaseAgent` (`app/agents/base.py`) |
| `app/models/` | `medgemma.py` (`Demo`, `Groq`, `Ollama`, `HuggingFaceLocal`, `HuggingFaceApi`) and `groq_client.py` (`GroqQwenClient`, `DemoQwenClient`) |
| `app/rag/` | `chunking.py`, `embeddings.py`, `ingestion.py`, `qdrant_client.py`, `retriever.py` |
| `app/clinical_scores/` | Deterministic calculators: `heart_score.py`, `pe_pathway.py`, `sepsis_pathway.py` |
| `app/clinical_verification/` | `evaluator.py`, `age_boundary_checker.py`, `discordance_detector.py`, `missing_data_engine.py` |
| `app/schemas/` | `clinical_state.py` (`PatientInput`, `ClinicalState`, `new_state`) and `common.py` (`AgentResult`, `AgentError`, `ErrorCode`) |
| `app/utils/` | `json_extract.py`, `prompt_compaction.py` |
| `data/knowledge_base/` | Curated clinical guideline summaries + `00_Source_Register/source_register.json` |
| `frontend/` | React + Vite + Tailwind UI (`src/components/`, `public/samples/`, `nginx.conf`, `Dockerfile`) |
| `scripts/ingest_kb.py` | CLI knowledge-base ingestion script |
| `demo.py` | Standalone CLI end-to-end demo (`python demo.py [--real]`) |
| `tests/` | `pytest` unit, integration, clinical verification, RAG, and API test suite |

---

## 3. Clinical Safety & Governance Controls
- **Zero Arithmetic Hallucinations**: Lab abnormal/normal flags and all 11 clinical scores are computed deterministically in Python (`app/agents/lab/agent.py`, `app/clinical_scores/*`).
- **Missing Data Refusal**: `heart_score.py` refuses to fabricate a total HEART score when ECG or Troponin is missing; `missing_data_engine.py` flags pathway-conditional gaps.
- **Age Boundary Enforcement**: `age_boundary_checker.py` prevents adult scoring pathways (e.g., adult Wells/PERC/HEART) from being applied to pediatric patients (`< 18` years) without warning.
- **Discordance vs. Contradiction**: `discordance_detector.py` distinguishes expected clinical discordance (e.g., normal CXR in acute PE) from true factual contradictions.
- **RAG Provenance & Governance**: Only chunks with `governance_status="approved"` are retrieved; `ingestion.py` maps `00_Source_Register/source_register.json` metadata (`doc_id`, `issuing_organization`, `guideline_version`, `document_sha256`, `allowed_agents`) onto every chunk.
- **Clinician Oversight**: Every summary and SBAR handoff is framed as decision support requiring licensed clinician review.
