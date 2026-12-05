# Medora · AI Hospital Multi-Agent Clinical Decision Support Platform

**Medora** is a multi-agent clinical decision-support prototype powered by
**LangGraph**, **Groq (Qwen)**, **MedGemma**, and **Qdrant**. It combines six
specialised agents with deterministic clinical scores, verification checks,
retrieval-augmented evidence, and an SBAR handoff.

> [!IMPORTANT]
> **Clinical disclaimer:** This is an investigational clinical decision-support
> prototype, not an autonomous diagnostic medical device. Every recommendation
> is framed for licensed physician review. The knowledge base contains curated
> educational summaries, not the publisher's full guideline text — verify
> against the original source before any clinical use.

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
is otherwise sequential. See [`docs/architecture.md`](docs/architecture.md)
for the state contract, agent envelope, and deployment details.

---

## Key Features

1. **Zero-setup offline demo (`DEMO_MODE=true`)** — runs without GPUs, cloud
   credentials, or API keys. MedGemma, embeddings, and Qwen each have
   deterministic offline backends.
2. **Deterministic lab evaluation** — values are compared against reference
   ranges in Python before any model interprets them, avoiding arithmetic
   hallucinations.
3. **Deterministic clinical scores and verification** — HEART, Wells/PERC/
   YEARS, age-adjusted D-dimer, qSOFA/SIRS/NEWS2/Sepsis-3, age-boundary
   checks, discordance analysis, and missing-data reporting.
4. **Radiology image validation and optional vision** — validates format,
   dimensions, size (up to 10 MB), and content type before a model call. Real
   image understanding is available through Ollama MedGemma vision; demo mode
   returns a clearly labelled placeholder.
5. **Semantic RAG with Qdrant** — deterministic chunk IDs, idempotent
   ingestion, embedded local mode or a remote Qdrant server, and optional
   sentence-transformers embeddings.
6. **Live step-by-step dashboard** — SSE streaming from
   `POST /api/v1/cases/stream` lights up each agent as it completes.
7. **SBAR handoff** — copy or download the structured handoff as a text file.
8. **Environment-swappable backends** — configure `DEMO_MODE`,
   `MEDGEMMA_BACKEND`, `GROQ_API_KEY`, `EMBEDDING_BACKEND`, and `QDRANT_URL`
   without code changes.

---

## Quickstart (demo mode)

Requires Python 3.11+.

```bash
git clone https://github.com/Ibrahimhussein711/AI-hospital-multi-agent-system.git
cd AI-hospital-multi-agent-system
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/ingest_kb.py
uvicorn app.main:app --reload --port 8000
```

Open **http://localhost:8000**. The dashboard is served from the committed
`frontend/dist` build.

> A `.env` file is optional. The defaults run entirely in demo mode; copy
> `.env.example` to `.env` only when you want to change settings.

### Rebuild the dashboard (after frontend changes)

Requires Node.js 18+.

```bash
cd frontend
npm ci
npm run build
```

The backend serves `frontend/dist`. If `dist` is absent it falls back to the
legacy single-file `frontend/index.html`.

---

## Docker

```bash
docker compose up --build
```

- Dashboard: **http://localhost:3000**
- API: **http://localhost:8000**
- Qdrant: **http://localhost:6333**

A fresh clone works without creating `.env`: the compose defaults are
`DEMO_MODE=true` and `MEDGEMMA_BACKEND=demo`. To use real backends, either
export the variables in your shell or `cp .env.example .env` and edit it.
`docker compose` also reads `.env` automatically for interpolation.

The app container's health check calls the public `/api/v1/health` endpoint,
so it keeps working even when `API_KEY` is configured.

---

## Real model backends

Every backend is selected independently.

| Setting | Options | Notes |
|---|---|---|
| `MEDGEMMA_BACKEND` | `demo` (default), `groq`, `huggingface_local`, `huggingface_api`, `ollama` | Agents. Groq needs `GROQ_API_KEY`; HF local needs the optional local-model requirements and a GPU; Ollama needs a pulled MedGemma model. |
| `GROQ_MODEL` | default `qwen/qwen3.8-27b` | Final synthesis / RAG. Falls back to the demo template on errors or rate limits. |
| `GROQ_AGENT_MODEL` | empty = `GROQ_MODEL` | Optional separate model for the triage/lab/reasoning agents to spread rate limits. |
| `EMBEDDING_BACKEND` | `demo` (default), `sentence_transformers` | Re-ingest after switching; vectors are not compatible. |
| `QDRANT_URL` | empty = embedded local store | Set to a Qdrant server for concurrent API + CLI access. |
| `OLLAMA_RADIOLOGY_MODEL` | default `medgemma:4b` | Real image understanding uses Ollama MedGemma vision. |

When a real backend is unavailable, the system logs a warning and falls back
to the deterministic demo backend instead of failing to start. The active
models are reported by `/api/v1/health` and in each agent's `model_used`.

### API key

Set `API_KEY` to require `X-API-Key` on every API route except `/health`.
Rebuild the dashboard with `VITE_API_KEY=<key>` (see
`frontend/.env.example`) so the bundled UI sends it.

---

## CLI demo

```bash
python demo.py
```

Runs a synthetic ACS case through all six agents using the offline backends
and prints the trace, deterministic scores, summary, and SBAR handoff.

The CLI uses a separate embedded Qdrant folder (`data/qdrant_local_demo`) and
populates it on first run, so it also works while the API server is running.

```bash
MEDGEMMA_BACKEND=groq GROQ_API_KEY=... python demo.py --real
```

`--real` requires a non-demo `MEDGEMMA_BACKEND` and its credentials.

---

## Tests

```bash
pytest -q
```

Expected: **94 passed**. The suite covers graph orchestration, all six agents,
clinical scores, verification, vector RAG, API endpoints, and regression
cases.

```bash
# Individual agents
pytest tests/test_triage.py tests/test_lab.py tests/test_radiology.py tests/test_reasoning.py -v

# Deterministic scores and clinical verification
pytest tests/test_clinical_scores.py tests/test_clinical_verification.py -v

# RAG & Qdrant vector search
pytest tests/test_rag.py tests/test_rag_shared.py -v

# End-to-end workflow, scenarios, and FastAPI endpoints
pytest tests/test_workflow.py tests/test_clinical_scenarios.py tests/test_api.py -v
```

CI runs the backend suite on Python 3.11 and 3.12 and builds the frontend on
every push and pull request.

---

## Project Structure

```
├── app/
│   ├── agents/                  # Triage, Lab, Radiology, Reasoning, RAG, Final
│   ├── api/                     # FastAPI routes, schemas, SSE streaming
│   ├── clinical_scores/         # HEART, Wells/PERC/YEARS, qSOFA/SIRS/NEWS2/Sepsis-3
│   ├── clinical_verification/   # Age boundaries, discordance, missing-data engine
│   ├── graph/                   # LangGraph state and workflow
│   ├── models/                  # MedGemma and Groq/Qwen clients + demo fallbacks
│   ├── rag/                     # Qdrant, chunking, embeddings, ingestion, retrieval
│   ├── schemas/                 # Clinical state and shared contracts
│   ├── config.py                # Environment-driven settings
│   └── main.py                  # FastAPI application entry point
├── data/                        # Clinical knowledge base and local Qdrant store
├── docs/                        # Architecture, agents, RAG, setup, improvements
├── frontend/                    # React/Vite dashboard (dist served by FastAPI)
├── scripts/                     # CLI utilities (ingest_kb.py)
├── tests/                       # 94 unit and integration tests
├── demo.py                      # End-to-end CLI demo (offline or --real)
├── docker-compose.yml           # App + dashboard + standalone Qdrant
└── requirements.txt
```

---

## Documentation

- **[Graduation Project Documentation (`project_documentation/README.md`)](project_documentation/README.md)** — complete academic documentation, architecture diagrams, E2E screenshots, presentation deck, and verification/delivery reports.
- [`docs/PROJECT_DOCUMENTATION.md`](docs/PROJECT_DOCUMENTATION.md) — full system overview, repository map, and safety controls.
- [`docs/architecture.md`](docs/architecture.md) — pipeline, state contract,
  deployment, security, and known limitations.
- [`docs/SETUP_AND_USAGE.md`](docs/SETUP_AND_USAGE.md) — Docker, local Python, and environment setup.
- [`docs/TESTING.md`](docs/TESTING.md) — automated test suite and coverage guide.
- [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md) — operational constraints and fallbacks.
- [`docs/FINAL_ENGINEERING_AUDIT.md`](docs/FINAL_ENGINEERING_AUDIT.md) — comprehensive engineering audit report.
- [`docs/agents.md`](docs/agents.md) — what each agent does and its error modes.
- [`docs/rag.md`](docs/rag.md) — retrieval pipeline and knowledge-base
  ingestion.
- [`docs/setup.md`](docs/setup.md) — environment variables and backend setup.
- [`docs/improvements.md`](docs/improvements.md) — design decisions and
  additions beyond the original plan.

---

## Data provenance

`data/knowledge_base/` contains curated summaries of published guidance
(ACS, PE, sepsis, risk scores, laboratory references, radiology, reporting
templates, and safety/governance material). Each entry is tracked in
`data/knowledge_base/00_Source_Register/source_register.json` with its title,
organisation, version, source URL, and SHA-256.

These files are **summaries for demonstration and education**, not the
publishers' full text, and they are not a substitute for institutional
protocols or licensed point-of-care resources. The dashboard labels them as
curated summaries for that reason.

---

## License

MIT — see [`LICENSE`](LICENSE). The software is a prototype provided for
demonstration and research; it is not a certified medical device.
