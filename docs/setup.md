# Setup

## Quickstart (demo mode — no accounts, no GPU, no network)

```bash
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python scripts/ingest_kb.py                          # populate the demo knowledge base
uvicorn app.main:app --reload
```

Open http://localhost:8000 — the frontend is served directly by the backend.
Submit a case; all six agents complete using the built-in deterministic demo
backends. A `.env` file is optional; the defaults are already demo-safe.

Run the test suite:

```bash
pytest -q
```

Expected: `93 passed`.

## Docker

```bash
docker compose up --build
```

This starts the dashboard (port 3000), the app (port 8000), and a real Qdrant
server (port 6333), and points `QDRANT_URL` at it. It runs in `DEMO_MODE` by
default, so a fresh clone needs no `.env`. To change settings, copy
`.env.example` to `.env` or export variables in your shell before
`docker compose up`.

The container health check uses the public `/api/v1/health` endpoint, so it
works even when `API_KEY` is set.

## Switching to real models

Every backend is chosen independently via environment variables (`.env`) —
mix and match freely.

### MedGemma (Triage / Lab / Radiology / Clinical Reasoning)

| `MEDGEMMA_BACKEND` | What it does | Extra requirements |
|---|---|---|
| `demo` (default) | Deterministic offline heuristic engine | none |
| `groq` | Calls a Groq-hosted agent model | `GROQ_API_KEY`; `GROQ_AGENT_MODEL` optional |
| `huggingface_local` | Runs `google/medgemma-4b-it` locally via `transformers` | `pip install -r requirements-local-models.txt`; GPU strongly recommended; `huggingface-cli login` (gated model) |
| `huggingface_api` | Calls the HuggingFace Inference API | `HUGGINGFACE_API_TOKEN` |
| `ollama` | Calls a local Ollama server | Ollama running locally with a MedGemma GGUF pulled |

If a real backend fails to initialise (missing package, missing token), the
system logs a warning and **falls back to the demo backend** rather than
failing to start — see `app/models/medgemma.py:build_medgemma_client`.

Real image understanding is currently provided by **Ollama MedGemma vision**
only. Configure `OLLAMA_BASE_URL` and pull `OLLAMA_RADIOLOGY_MODEL`
(default `medgemma:4b`) before setting `DEMO_MODE=false` if you want actual
image reads. In demo mode, image uploads return a clearly labelled placeholder.

### Qwen on Groq (Medical RAG synthesis / Final Agent)

Set `GROQ_API_KEY` and optionally `GROQ_MODEL` (default
`qwen/qwen3.8-27b`). `GROQ_AGENT_MODEL` can point the triage/lab/reasoning
agents at a second model to spread rate limits. Falls back to
`DemoQwenClient` (a template-based synthesizer) if not set or if Groq is
rate-limited.

### Embeddings (RAG)

Set `EMBEDDING_BACKEND=sentence_transformers` (and install
`requirements-local-models.txt`) for real semantic embeddings instead of the
demo hashing embedder. **Re-ingest your knowledge base after switching** —
vectors from different embedders are not compatible.

### Qdrant

Leave `QDRANT_URL` empty for the embedded local store (default), or set it to
a real server/cluster URL (+ `QDRANT_API_KEY` if needed).

Embedded Qdrant takes an exclusive file lock. The API uses
`data/qdrant_local`; `python demo.py` uses `data/qdrant_local_demo` so the two
can run at the same time. Set `QDRANT_URL` if you need several processes to
share one store.

## Security / operational settings

- `API_KEY` — if set, every `/api/*` request except `/health` must send
  `X-API-Key: <value>`. Rebuild the dashboard with `VITE_API_KEY=<value>`
  (see `frontend/.env.example`) so the UI sends it.
- `CORS_ALLOW_ORIGINS` — restrict from `["*"]` before any non-local use.
- `RATE_LIMIT_PER_MINUTE` — per-client-IP sliding window (single-process only;
  use a shared store for multi-worker deployments).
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
  clinical_scores/    Deterministic HEART / PE / sepsis scores
  clinical_verification/  Age boundaries, discordance, missing-data engine
  utils/              Small shared helpers (JSON extraction, prompt compaction)
  main.py             App factory, middleware, static frontend serving
  config.py           All settings (env-driven)
frontend/             React/Vite dashboard (src, dist, Dockerfile, nginx.conf)
data/knowledge_base/  Curated guideline summaries + source register
scripts/ingest_kb.py  CLI to (re-)ingest the knowledge base
tests/                pytest suite (93 tests, all against demo backends)
docs/                 This documentation
```

## Troubleshooting

- **`python demo.py` cannot open the Qdrant store** — an older version shared
  the API server's folder. Current versions use a separate demo folder; if you
  set `QDRANT_URL`, make sure the server is reachable.
- **Image upload takes a long time in real mode** — the Ollama vision call has
  a 240-second timeout. Confirm `OLLAMA_BASE_URL` is reachable and the model is
  pulled; demo mode never calls Ollama.
- **Groq returns 429** — the clients fall back to the demo backend. Set
  `GROQ_AGENT_MODEL` to spread agent traffic across two models, or wait for the
  per-minute window to reset.
