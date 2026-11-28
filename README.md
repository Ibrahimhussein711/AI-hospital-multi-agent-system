# Medora · AI Hospital Multi-Agent Clinical Decision Support Platform

**Medora** is a state-of-the-art multi-agent medical clinical intelligence platform powered by **LangGraph**, **Groq AI (Qwen 27B)**, **MedGemma**, and **Qdrant Vector Database**.

A complete multi-agent clinical decision-support platform designed with LangGraph orchestration, specialized clinical agents (Triage, Laboratory, Radiology, Clinical Reasoning, Medical RAG, and Final Physician Synthesis), a FastAPI backend with Server-Sent Events (SSE) streaming, and an interactive clinical dashboard.

> [!IMPORTANT]
> **Clinical Disclaimer:** This system is an investigational clinical decision-support prototype, not an autonomous diagnostic medical device. Every recommendation is framed for licensed physician review.

---

## Architecture Overview

```mermaid
graph TD
    START([Patient Case Input]) --> Triage[Triage Agent]
    START --> Lab[Laboratory Agent]
    START --> Radiology[Radiology Agent]
    Triage --> Clinical[Clinical Reasoning Agent + Deterministic Scores]
    Lab --> Clinical
    Radiology --> Clinical
    Clinical --> RAG[Medical RAG Agent: Qdrant Vector DB]
    RAG --> Final[Final Synthesis Agent: Groq / Qwen]
    Final --> END([Physician Case Summary + SBAR Handoff])
```

Triage, Laboratory, and Radiology run in parallel from the initial patient
input. Laboratory and Radiology return successful "no data provided" results
when those inputs are absent, then fan in to Clinical Reasoning. The pipeline
is otherwise sequential.

---

## Key Features & Capabilities

1. **Zero-Setup Offline Demo (`DEMO_MODE=true`):**
   Runs instantly without GPUs, cloud credentials, or external API keys. MedGemma, embeddings, and Qwen each have deterministic offline backends.
2. **Deterministic Lab Value Evaluation:**
   Laboratory values are compared deterministically against reference ranges in Python before contextual model interpretation, preventing LLM arithmetic hallucinations.
3. **Radiology Image Preprocessing & Validation:**
   Validates image format, dimensions, size limits (up to 10MB), and content types before passing to vision backends.
4. **Semantic Vector Search (Qdrant):**
   Full RAG retrieval pipeline with sha256-based idempotent chunking, local/sentence-transformers embeddings, and Qdrant (embedded local mode or a remote cluster).
5. **Model Backends:**
   - **MedGemma**: demo heuristics, local HuggingFace (`google/medgemma-4b-it`), HuggingFace Inference API, Groq, or Ollama.
   - **Final synthesis**: Groq Qwen, with a deterministic template fallback.
6. **Live Step-by-Step Visualization:**
   FastAPI SSE streaming (`POST /api/v1/cases/stream`) streams each agent's execution status to the React dashboard in real time.
7. **Environment-Swappable Backends:**
   Configure `DEMO_MODE`, `MEDGEMMA_BACKEND`, `GROQ_API_KEY`, `EMBEDDING_BACKEND`, and `QDRANT_URL`; no code changes are required.

---

## Quickstart

### 1. Installation

Requires Python 3.11+ and Node.js 18+ only if you want to rebuild the frontend.

```bash
git clone https://github.com/Ibrahimhussein711/AI-hospital-multi-agent-system.git
cd AI-hospital-multi-agent-system
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Populate the Clinical Knowledge Base (Qdrant)

```bash
python scripts/ingest_kb.py
```

### 3. Run the Web Dashboard & API

```bash
uvicorn app.main:app --reload --port 8000
```
Open **http://localhost:8000** in your browser to access the interactive Clinical Dashboard:
- Choose from preset clinical cases or enter custom patient vitals and symptoms.
- Watch live agent-by-agent execution through SSE streaming.
- Review triage urgency, laboratory abnormalities, imaging reads, differential diagnosis probabilities, deterministic risk scores, and cited clinical evidence.

The dashboard is served from the committed `frontend/dist` build. To rebuild it after frontend changes:

```bash
cd frontend
npm ci
npm run build
```

---

## CLI Demos

### Offline Demo Backends
```bash
python demo.py
```
Runs one synthetic ACS case through all six agents using the deterministic
offline backends and prints the execution trace, deterministic scores, final
summary, and SBAR handoff.

### Configured Real Backends
```bash
MEDGEMMA_BACKEND=groq GROQ_API_KEY=... python demo.py --real
```
`--real` requires a non-demo `MEDGEMMA_BACKEND` and its credentials. Real
deployments can also use `huggingface_local`, `huggingface_api`, or `ollama`.

---

## Running the Automated Test Suite

Run the full pytest suite (74 tests covering graph orchestration, all six agents, clinical scores, verification, vector RAG, and FastAPI endpoints):

```bash
pytest -q
```

Expected output: `74 passed`.

To run specific test modules:
```bash
# Individual agents
pytest tests/test_triage.py tests/test_lab.py tests/test_radiology.py tests/test_reasoning.py -v

# Deterministic scores and clinical verification
pytest tests/test_clinical_scores.py tests/test_clinical_verification.py -v

# RAG & Qdrant vector search
pytest tests/test_rag.py tests/test_rag_shared.py -v

# End-to-end workflow, synthetic cases, and FastAPI endpoints
pytest tests/test_workflow.py tests/test_clinical_scenarios.py tests/test_api.py -v
```

---

## Docker Deployment

To run the application alongside a standalone Qdrant vector database server in Docker:

```bash
docker compose up --build
```
The application will be available at `http://localhost:8000` and Qdrant at `http://localhost:6333`.

---

## Project Structure

```
├── app/
│   ├── agents/                  # Triage, Lab, Radiology, Reasoning, RAG, Final
│   ├── api/                     # FastAPI routes, schemas, and SSE streaming
│   ├── clinical_scores/         # HEART, Wells/PERC/YEARS, qSOFA/SIRS/NEWS2/Sepsis-3
│   ├── clinical_verification/   # Age boundaries, discordance, missing-data engine
│   ├── graph/                   # LangGraph state and workflow
│   ├── models/                  # MedGemma and Groq/Qwen clients + demo fallbacks
│   ├── rag/                     # Qdrant, chunking, embeddings, ingestion, retrieval
│   ├── schemas/                 # Clinical state and shared contracts
│   ├── config.py                # Environment-driven settings
│   └── main.py                  # FastAPI application entry point
├── data/                        # Clinical knowledge base and local Qdrant store
├── frontend/                    # React/Vite dashboard (dist served by FastAPI)
├── scripts/                     # CLI utilities (ingest_kb.py)
├── tests/                       # 74 unit and integration tests
├── demo.py                      # End-to-end CLI demo (offline or --real)
├── docker-compose.yml           # App + standalone Qdrant services
└── requirements.txt
```
