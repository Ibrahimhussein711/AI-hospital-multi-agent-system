# Setup

## Quickstart (demo mode — no accounts, no GPU, no network)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python scripts/ingest_kb.py                          # populate the demo knowledge base
uvicorn app.main:app --reload
```

Open http://localhost:8000 — the frontend is served directly by the
backend. Submit a case; you'll see all six agents complete using the
built-in deterministic demo backends.

Run the test suite:

```bash
pytest
```

## Docker

```bash
docker compose up --build
```

This starts the app (port 8000) and a real Qdrant server (port 6333) and
points `QDRANT_URL` at it. Still runs in `DEMO_MODE` by default — set
`GROQ_API_KEY` etc. in your shell before `docker compose up` to use real
models instead (see below).

## Switching to real models

Every backend is chosen independently via environment variables
(`.env`) — mix and match freely.

### MedGemma (Triage / Lab / Radiology / Clinical Reasoning)

| `MEDGEMMA_BACKEND` | What it does | Extra requirements |
|---|---|---|
| `demo` (default) | Deterministic offline heuristic engine | none |
| `huggingface_local` | Runs `google/medgemma-4b-it` locally via `transformers` | `pip install -r requirements-local-models.txt`; GPU strongly recommended; `huggingface-cli login` (gated model) |
| `huggingface_api` | Calls the HuggingFace Inference API | `HUGGINGFACE_API_TOKEN` |
| `ollama` | Calls a local Ollama server | Ollama running locally with a MedGemma GGUF pulled |

If a real backend fails to initialize (missing package, missing token),
the system logs a warning and **falls back to the demo backend** rather
than failing to start — see `app/models/medgemma.py:build_medgemma_client`.

### Qwen on Groq (Medical RAG synthesis / Final Agent)

Set `GROQ_API_KEY` and optionally `GROQ_MODEL` (default
`qwen/qwen3-32b`). Falls back to `DemoQwenClient` (a template-based
synthesizer) if not set.

### Embeddings (RAG)

Set `EMBEDDING_BACKEND=sentence_transformers` (and install
`requirements-local-models.txt`) for real semantic embeddings instead of
the demo hashing embedder. **Re-ingest your knowledge base after
switching** — vectors from different embedders are not compatible.

### Qdrant

Leave `QDRANT_URL` empty for the embedded local store (default), or set
it to a real server/cluster URL (+ `QDRANT_API_KEY` if needed).

## Security / operational settings

- `API_KEY` — if set, every `/api/*` request must send `X-API-Key: <value>`.
- `CORS_ALLOW_ORIGINS` — restrict from `["*"]` before any non-local use.
- `RATE_LIMIT_PER_MINUTE` — per-client-IP sliding window (single-process
  only; use a shared store for multi-worker deployments).
- `LOG_JSON=true` — structured JSON logs for shipping to a log aggregator.

## Project layout

```
app/
  agents/            One folder per agent: schemas.py, prompts.py, agent.py
  graph/              LangGraph StateGraph wiring (workflow.py)
  models/             MedGemma / Qwen client abstractions (+ demo fallbacks)
  rag/                Chunking, embeddings, Qdrant wrapper, ingestion, retriever
  schemas/            Shared AgentResult envelope + ClinicalState
  api/                FastAPI routes, request/response schemas, auth
  utils/              Small shared helpers (JSON extraction from model output)
  main.py             App factory, middleware, static frontend serving
  config.py           All settings (env-driven)
frontend/index.html   Single-file clinical dashboard UI
data/knowledge_base/   Sample RAG source documents
scripts/ingest_kb.py   CLI to (re-)ingest the knowledge base
tests/                 pytest suite (all runs against the demo backends)
docs/                  This documentation
```
