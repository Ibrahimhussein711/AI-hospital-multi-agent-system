# Medora · AI Hospital Multi-Agent Clinical Decision Support Platform

**Medora** is a state-of-the-art multi-agent medical clinical intelligence platform powered by **LangGraph**, **Groq AI (Qwen 27B)**, **MedGemma**, and **Qdrant Vector Database**.

A complete multi-agent clinical decision-support platform designed with LangGraph orchestration, specialized clinical agents (Triage, Laboratory, Radiology, Clinical Reasoning, Medical RAG, and Final Physician Synthesis), a FastAPI backend with Server-Sent Events (SSE) streaming, and an interactive clinical dashboard.

> [!IMPORTANT]
> **Clinical Disclaimer:** This system is an investigational clinical decision-support prototype, not an autonomous diagnostic medical device. Every recommendation is framed for licensed physician review.

---

## Architecture Overview

```mermaid
graph TD
    START([Patient Case Input]) --> Triage[Triage Agent: MedGemma]
    Triage --> LabGate{Has Lab Data?}
    Triage --> RadGate{Has Imaging?}
    
    LabGate -- Yes --> Lab[Laboratory Agent: Range Classification + MedGemma]
    LabGate -- No --> SkipLab[Skip Lab]
    
    RadGate -- Yes --> Rad[Radiology Agent: Image Preprocessing + Findings]
    RadGate -- No --> SkipRad[Skip Radiology]
    
    Lab --> Clinical[Clinical Reasoning Agent: Differential Diagnosis]
    SkipLab --> Clinical
    Rad --> Clinical
    SkipRad --> Clinical
    
    Clinical --> RAGGate{Needs Clinical Evidence?}
    RAGGate -- Yes --> RAG[Medical RAG Agent: Qdrant Vector DB]
    RAGGate -- No --> SkipRAG[Skip RAG]
    
    RAG --> Final[Final Synthesis Agent: Groq / Qwen]
    SkipRAG --> Final
    Final --> END([Structured Physician Case Summary])
```

---

## Key Features & Capabilities

1. **Zero-Setup Offline Demo Fallbacks (`DEMO_MODE=true`):**
   Runs instantly without requiring GPUs, cloud credentials, or external API keys. Every component has a deterministic offline heuristic fallback.
2. **Deterministic Lab Value Evaluation:**
   Laboratory values are compared deterministically against reference ranges in Python before contextual model interpretation, preventing LLM arithmetic hallucinations.
3. **Radiology Image Preprocessing & Validation:**
   Validates image format, dimensions, size limits (up to 10MB), and content types before passing to vision backends.
4. **Semantic Vector Search (Qdrant):**
   Full RAG retrieval pipeline with sha256-based idempotent chunking, local/sentence-transformers embeddings, and Qdrant vector database (supports both local embedded mode and remote cluster).
5. **Real Model Integrations:**
   - **MedGemma**: Supports local HuggingFace (`google/medgemma-4b-it`), HuggingFace Inference API, and local Ollama.
   - **Groq**: High-speed LLM inference using Qwen / Llama models.
6. **Live Step-by-Step Visualization:**
   FastAPI SSE streaming (`POST /api/v1/cases/stream`) streams each agent's execution status to the frontend dashboard in real-time.
7. **Swappable Dependency Injection:**
   Run with either 100% Mock Agents, 100% Real Agents, or mixed bundles via `AgentBundle`.

---

## Quickstart

### 1. Installation

```bash
git clone https://github.com/Ibrahimhussein711/AI-hospital-multi-agent-system.git
cd AI-hospital-multi-agent-system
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
- Choose from preset clinical cases (e.g., Pneumonia with X-ray, Diabetic Ketoacidosis with lab panels, Tension headache) or enter custom patient vitals and symptoms.
- Watch live agent-by-agent execution through SSE streaming.
- Review triage urgency, laboratory abnormalities, imaging reads, differential diagnosis probabilities, and cited clinical evidence.

---

## CLI Demos

### Mock Agents Demo (Fast Coordinator Verification)
```bash
python demo.py
```

### Real Agents Demo (MedGemma, Qdrant RAG, Groq/Qwen)
```bash
python demo.py --real
```

---

## Running the Automated Test Suite

Run the full pytest suite (41 tests covering graph orchestration, all 6 agents, vector RAG, and FastAPI endpoints):

```bash
pytest -v
```

Expected output: `41 passed`.

To run specific test modules:
```bash
# Coordinator and routing tests
pytest tests/test_graph.py -v

# Individual agents
pytest tests/test_triage.py tests/test_lab.py tests/test_radiology.py tests/test_reasoning.py -v

# RAG & Qdrant vector search
pytest tests/test_rag.py -v

# End-to-end workflow & FastAPI endpoints
pytest tests/test_workflow.py tests/test_api.py -v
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
├── agents/             # Production Agent adapters conforming to Agent protocol
│   ├── triage_agent.py
│   ├── lab_agent.py
│   ├── radiology_agent.py
│   ├── clinical_reasoning_agent.py
│   ├── rag_agent.py
│   └── final_summary_agent.py
├── app/                # Application Core & Real Backends
│   ├── agents/         # Real agent engines (Triage, Lab, Radiology, Reasoning, RAG, Final)
│   ├── api/            # FastAPI routes, schemas, and SSE streaming
│   ├── graph/          # LangGraph state graph & workflow
│   ├── models/         # MedGemma client (local/API/Ollama) & Groq client
│   ├── rag/            # Qdrant client, chunking, embeddings & retriever
│   ├── schemas/        # Clinical state and common schemas
│   └── main.py         # FastAPI application entry point
├── config/             # Configuration & environment settings
├── data/               # Knowledge base guidelines & vector store persistence
├── frontend/           # Single-page interactive clinical dashboard (HTML/JS/CSS)
├── graph/              # LangGraph Supervisor (builder, conditional routing, nodes)
├── mocks/              # Mock agents for fast offline coordinator tests
├── schemas/            # Strict Pydantic contracts (patient data, agent IO, trace)
├── scripts/            # CLI utilities (e.g., ingest_kb.py)
├── services/           # Service boundary (run_patient_workflow, agent bundles)
├── state/              # Shared HospitalState with append reducers
├── tests/              # 41 unit and integration tests
├── demo.py             # CLI runner with --mock and --real support
└── docker-compose.yml  # Containerization & services setup
```
