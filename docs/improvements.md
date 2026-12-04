# Improvements made beyond the original project plan

The original plan (`medical_multi_agent_project_plan.md`) specified the
agent architecture, schemas, and testing expectations thoroughly. The
items below are things added or changed on top of it, and why.

## 1. A working "demo mode" for every external dependency

The original plan assumes MedGemma (a gated, GPU-hungry model), Groq/Qwen
API access, and a running Qdrant instance are all available. In practice
that means the project can't be cloned and run in under a few minutes by
someone without accounts/hardware set up — which makes it much harder to
demo, grade, or onboard a new contributor to.

Every model/vector-store client now has a deterministic, offline fallback
(`app/models/medgemma.py`, `app/models/groq_client.py`,
`app/rag/embeddings.py`, Qdrant's embedded local mode). `demo_mode=true`
is the default, so `pip install -r requirements.txt && uvicorn
app.main:app` gives a fully working, end-to-end pipeline immediately.
Switching any single component to a real backend is one environment
variable — no code changes (`docs/setup.md`).

## 2. A live-progress UI instead of a single spinner

`POST /api/v1/cases/stream` streams Server-Sent Events as each LangGraph
node completes, so the frontend can light up Triage → Lab/Radiology →
Reasoning → Evidence → Summary as they actually finish, instead of
showing one opaque "processing…" spinner for the whole multi-agent run
(which, with real models, can take a noticeable amount of time). This
also makes partial failures visible immediately at the stage that failed,
rather than only in a final error blob.

## 3. Deterministic, not model-generated, lab value classification

The plan doesn't specify this, but asking a language model to compare a
lab value against a reference range is asking it to potentially get
arithmetic wrong. `app/agents/lab/agent.py` does that classification in
plain Python and only invokes the model for *contextual interpretation*
of already-classified abnormal findings — and skips the model call
entirely when every value is normal.

## 4. Idempotent RAG ingestion

Deterministic chunk IDs (`sha256(filename:chunk_index)`) mean re-running
`scripts/ingest_kb.py` on the same document *overwrites* rather than
duplicates its vectors. The plan's test list calls out "duplicate
documents" as a case to handle; this makes it a non-issue by
construction rather than something to detect and reject after the fact.

## 5. A single agent-result contract across all six agents

`AgentResult`/`AgentStatus`/`ErrorCode` (`app/schemas/common.py`) is
shared by every agent, with a `success`/`partial`/`error` status, a typed
error code, and a `recoverable` flag that `BaseAgent.run()` uses to decide
whether to retry. This is what lets the frontend and tests handle any
agent's output uniformly instead of each agent inventing its own error
shape.

## 6. Retry/backoff, structured logging, request correlation

`BaseAgent.run()` retries recoverable failures with linear backoff
(`AGENT_MAX_RETRIES`/`AGENT_RETRY_BACKOFF_SECONDS`). `app/logging_config.py`
attaches a per-request correlation id to every log line (from
`X-Request-Id` or generated) and structured JSON output is available for
log aggregation — neither logs raw patient payloads, only shapes/status.

## 7. Basic operational hardening

API-key auth (optional, via `X-API-Key`), CORS configuration, and an
in-memory sliding-window rate limiter are wired into `app/main.py`. None
of this was in the original plan, but shipping an HTTP API with none of
it is not something to hand to even a demo audience.

## 8. Image validation before any model call

`app/agents/radiology/preprocessing.py` validates size, content-type,
and (if Pillow is available) actually opens the image before it reaches
a model — the plan's testing checklist calls for handling "corrupted
image data" and "unsupported file format," which this makes an explicit,
tested error path (`UNSUPPORTED_MEDIA_TYPE`) rather than an unhandled
exception deep in a model call.

## 9. Multimodal radiology via Ollama MedGemma vision

Image uploads are validated (format, size, content type, Pillow decode) before
any model call. In real mode, the Radiology agent sends the image to Ollama
MedGemma vision (`OLLAMA_RADIOLOGY_MODEL`, default `medgemma:4b`) and parses a
structured finding. Demo mode deliberately does **not** call Ollama: it
returns a clearly labelled, low-confidence placeholder rather than a
fabricated finding. This keeps `DEMO_MODE=true` fully offline and prevents a
240-second vision timeout on machines without Ollama.
