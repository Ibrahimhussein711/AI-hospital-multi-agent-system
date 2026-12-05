# 08 · Backend and API Documentation

## 1. FastAPI Application (`app/main.py`)
- **Lifespan Hook**: Pre-warms `ClinicalWorkflow` at startup and auto-ingests `data/knowledge_base/` into Qdrant if the collection is empty.
- **Middleware**:
  - `CORSMiddleware` (`cors_allow_origins`, default `["*"]`).
  - `_request_id_middleware`: Propagates or generates `X-Request-Id` on every response.
  - `_rate_limit_middleware`: Per-client sliding window (`60 req/min`, pruned at `_MAX_TRACKED_CLIENTS = 2048`).
- **Static Serving**: When `frontend/dist` exists, serves `/`, `/assets`, `/samples`, and `/medora-logo*.png|.jpg`.

## 2. API Endpoints (`app/api/routes.py`, prefix `/api/v1`)
| Method & Path | Auth (`X-API-Key`) | Description |
| --- | --- | --- |
| `GET /api/v1/health` | Public | Returns `status`, `demo_mode`, `medgemma_backend`, `active_agent_model`, `active_synthesis_model`, `knowledge_base_documents`. |
| `POST /api/v1/cases` | Protected if `API_KEY` set | Synchronous `CaseSubmission` -> `CaseResponse` (no image). |
| `POST /api/v1/cases/with-image` | Protected if `API_KEY` set | Multipart `patient` JSON + `image` file; runs `workflow.run` via `anyio.to_thread.run_sync` to avoid blocking `/health`. |
| `POST /api/v1/cases/stream` | Protected if `API_KEY` set | Server-Sent Events (`text/event-stream`) emitting per-node progress and final `done` event. |
| `GET /api/v1/knowledge-base/documents` | Protected if `API_KEY` set | Lists KB files, sections, previews, `source_register.json` metadata, and `total_chunks`. |
| `GET /api/v1/knowledge-base/documents/{filename}` | Protected if `API_KEY` set | Fetches document content (with path-traversal protection). |
| `POST /api/v1/knowledge-base/documents/upload` | Protected if `API_KEY` set | Uploads `.md`/`.txt`/`.pdf` (max `10 MB`) and ingests immediately into Qdrant. |
