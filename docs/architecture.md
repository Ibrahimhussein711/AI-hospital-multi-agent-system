# Architecture

## Overview

Medora is a modular, multi-agent clinical decision-support prototype. A
clinician submits a case (symptoms, vitals, labs, and optionally an image);
six specialised agents process it in a LangGraph-orchestrated pipeline; the
result is a structured, evidence-linked, physician-facing summary — never a
diagnosis, and always framed for clinician review.

```
                        ┌─────────────┐
                        │   Patient   │
                        │    Input    │
                        └──────┬──────┘
                               │
             ┌─────────────────┼─────────────────┐
             ▼                 ▼                 ▼
        ┌─────────┐      ┌─────────┐       ┌───────────┐
        │ Triage  │      │   Lab   │       │ Radiology │
        │(MedGemma)│     │(rules + │       │(MedGemma  │
        │         │      │ MedGemma)│      │ multimodal)│
        └────┬────┘      └────┬────┘       └─────┬─────┘
             └─────────────────┼───────────────────┘
                               ▼
                     ┌───────────────────┐
                     │ Clinical Reasoning │  (MedGemma)
                     └─────────┬──────────┘
                               ▼
                     ┌───────────────────┐
                     │    Medical RAG     │  (Qdrant + Qwen)
                     └─────────┬──────────┘
                               ▼
                     ┌───────────────────┐
                     │    Final Agent     │  (Qwen/Groq)
                     └─────────┬──────────┘
                               ▼
                     ┌───────────────────┐
                     │ Physician Summary  │
                     └───────────────────┘
```

Triage, Lab, and Radiology run **in parallel** — each depends only on the
original patient input, not on each other's output. Clinical Reasoning fans
back in and requires all three before proceeding. From there the flow is
strictly sequential.

## Important architecture rule

**LangGraph is an orchestration layer only.** No agent module imports
`langgraph`. Every agent (`app/agents/*/agent.py`) is a plain Python class
with a `.run(payload) -> AgentResult` method that could be unit-tested,
reused, or called from a completely different orchestrator without
modification. `app/graph/workflow.py` is the only file that knows about
LangGraph; it adapts each agent into a graph node.

This separation is why `tests/test_triage.py` etc. never import `langgraph` —
they instantiate an agent directly.

## The state contract

`app/schemas/clinical_state.py` defines `ClinicalState`, the single
`TypedDict` every node reads from and writes to. Two reducer strategies are
used:

- **Last-write-wins** (the default) for fields owned by exactly one node
  (`triage_result`, `lab_result`, `clinical_reasoning`, …).
- **`operator.add`** (list concatenation) for `trace` and `errors`, because
  Triage/Lab/Radiology write to these concurrently in the same LangGraph
  superstep — without an additive reducer, LangGraph raises a concurrent-update
  error, or one node's trace entry silently overwrites another's.

## The agent result envelope

Every agent returns an `AgentResult` (`app/schemas/common.py`):

```python
AgentResult(status=..., agent=..., data=..., errors=[...], duration_ms=..., model_used=...)
```

`status` is one of `success`, `partial` (produced a result but with degraded
confidence, e.g. one upstream input was missing), or `error`. Callers — the API
layer, the frontend, tests — key off `status` first and never have to guess
whether `data` is trustworthy.

## Deterministic clinical layer

LLM output is never the only source of a risk score. `app/clinical_scores/`
and `app/clinical_verification/` compute:

- ACS HEART score and pathway flags.
- PE Wells / PERC / YEARS, age-adjusted D-dimer, and the 2026 AHA category
  (marked provisional unless the pathway is confirmed).
- Sepsis qSOFA / SIRS / NEWS2 / Sepsis-3 / septic-shock criteria.
- Age-boundary checks, discordance analysis, and missing-pathway-data reports.

These values are attached to the Clinical Reasoning and Final responses and
shown in the dashboard. The model explains and contextualises them; it does
not recalculate them.

## Retrieval-augmented generation

`app/rag/` implements a small, dependency-light RAG pipeline:

```
document (.md/.txt/.pdf) → clean_text → chunk_text → embed → Qdrant upsert
query (from Clinical Reasoning) → embed → Qdrant search (top-k) → Qwen synthesis
```

- Chunk IDs are deterministic (`sha256(filename:chunk_index)`), so re-ingesting
  a document overwrites rather than duplicates its vectors.
- The default embedder is a deterministic hashing embedder, so the pipeline
  works offline. Set `EMBEDDING_BACKEND=sentence_transformers` for semantic
  embeddings, then re-ingest.
- With `QDRANT_URL` unset, Qdrant runs in embedded local mode. Embedded Qdrant
  takes an exclusive file lock, so only one process can use a given folder.
  The CLI demo therefore uses `data/qdrant_local_demo` and the API uses
  `data/qdrant_local`; set `QDRANT_URL` to a server for concurrent access.

## Model backends and demo mode

Every external dependency (MedGemma, Qwen/Groq, embeddings, Qdrant) is optional
at startup. `demo_mode` defaults to `true`, which means:

- `app/models/medgemma.py` falls back to `DemoMedGemmaClient`, a deterministic
  rule engine that returns schema-valid JSON for each agent's prompt.
- `app/models/groq_client.py` falls back to `DemoQwenClient`, a template
  synthesizer.
- `app/rag/embeddings.py` falls back to `DemoHashingEmbedder`.
- `app/rag/qdrant_client.py` uses the embedded local store.

Real backends are selected independently with environment variables. Groq
errors, rate limits, and malformed JSON fall back to the demo clients and
record the fallback reason in `model_used`.

Real image understanding is currently provided by **Ollama MedGemma vision**
only. In demo mode the radiology agent returns a clearly labelled,
low-confidence placeholder instead of inventing a finding. Configure
`OLLAMA_BASE_URL` and pull `OLLAMA_RADIOLOGY_MODEL` before setting
`DEMO_MODE=false` if you want real image reads.

## API and security

`app/api/routes.py` exposes:

- `GET /api/v1/health` — public liveness/readiness probe.
- `POST /api/v1/cases` — synchronous case run.
- `POST /api/v1/cases/with-image` — multipart case run with an image.
- `POST /api/v1/cases/stream` — Server-Sent Events progress stream.
- `GET/POST /api/v1/knowledge-base/documents*` — list, read, and upload
  knowledge-base documents.

When `API_KEY` is set, every route **except `/health`** requires
`X-API-Key: <value>`. The bundled dashboard reads `VITE_API_KEY` at build
time; see `frontend/.env.example`. The Docker health check can therefore stay
unauthenticated.

The rate limiter in `app/main.py` is a single-process, in-memory sliding
window with periodic pruning of idle client keys. A multi-worker deployment
needs a shared store (e.g. Redis).

## Deployment

- `Dockerfile` builds the Python app; `frontend/Dockerfile` builds/serves the
  React dashboard through nginx.
- `docker-compose.yml` starts the app, the dashboard, and a standalone Qdrant
  server. It defaults to demo mode, so a fresh clone runs without keys or a
  GPU.
- `frontend/dist` is committed so `uvicorn app.main:app` can serve the
  dashboard without a Node build step.

## Observability

`app/logging_config.py` attaches a per-request correlation id (from
`X-Request-Id`, or generated) to every log line via middleware. Raw patient
payloads are never logged — only shapes, counts, and status. `ClinicalState.trace`
is an in-band audit trail of every node's status, duration, and model for a
given case, returned to the client alongside the result.

## Known limitations / where to extend

- The demo backends are intentionally simple rule engines, not clinically
  validated systems. Replace them with validated model backends before any
  non-demo use.
- Real radiology vision depends on a running Ollama server with a MedGemma
  vision model. The demo placeholder is not a radiology read.
- The rate limiter is single-process and in-memory.
- Cases are not persisted; the API is stateless. Add a database and audit
  trail before deployment in a real clinical environment.
- Knowledge-base documents are curated summaries. Verify them against the
  original publisher and keep the source register up to date.
- There is no user-level authentication or role model; `API_KEY` is a shared
  deployment secret, not a substitute for clinician identity.
