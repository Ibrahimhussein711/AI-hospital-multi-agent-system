# 03 · System Architecture

## 1. Architectural Overview
Medora follows a layered, modular architecture separating presentation, API transport, graph orchestration, domain agents, model/vector abstractions, and deterministic clinical logic:

- **Presentation Layer (`frontend/`)**: React 18 + Vite 5 + Tailwind CSS single-page application served by `nginx:alpine` on port `3000` (with `/api/` proxied to `medora-app:8000` using `proxy_read_timeout 300s` and `client_max_body_size 15M`), or directly by FastAPI from `frontend/dist/`.
- **API & Middleware Layer (`app/main.py`, `app/api/`)**: FastAPI application with CORS, `X-Request-Id` correlation middleware, sliding-window rate limiting, lifespan startup warming, and automatic KB population.
- **Orchestration Layer (`app/graph/workflow.py`, `app/schemas/clinical_state.py`)**: LangGraph `StateGraph` operating over a shared `ClinicalState` `TypedDict` with `operator.add` reducers for `trace` and `errors`.
- **Agent Layer (`app/agents/`)**: Six independent agents inheriting `BaseAgent` (`app/agents/base.py`) returning standardized `AgentResult` envelopes (`app/schemas/common.py`).
- **Deterministic Clinical Engine (`app/clinical_scores/`, `app/clinical_verification/`)**: Pure Python scoring and safety verification modules executed before LLM clinical reasoning.
- **Model & Storage Layer (`app/models/`, `app/rag/`)**: Swappable `MedGemmaClient`, `QwenClient`, `EmbeddingBackend`, and `QdrantStore` abstractions.

See [`diagrams/01_system_architecture.md`](diagrams/01_system_architecture.md) and [`diagrams/05_docker_deployment.md`](diagrams/05_docker_deployment.md).

## 2. Technology Stack
| Layer | Technology |
| --- | --- |
| Backend Framework | FastAPI `>=0.115.0`, Uvicorn `>=0.34.0`, Pydantic `>=2.10.0` |
| Orchestration | LangGraph `>=0.2.60`, LangChain Core `>=0.3.20` |
| Vector Database | Qdrant (`qdrant/qdrant:v1.12.4`, `qdrant-client>=1.12.0`) |
| Cloud LLM Provider | Groq (`groq>=0.15.0`, `openai/gpt-oss-120b` + `qwen/qwen3.8-27b`) |
| Local Vision Model | Ollama (`medgemma:4b` via `/api/chat`) |
| Image & PDF Processing | Pillow `>=10.0.0`, PyPDF `>=5.0.0` |
| Frontend | React 18, Vite 5.4, Tailwind CSS, Lucide Icons |
| Testing & CI | Pytest `>=8.0.0`, `pytest-asyncio`, GitHub Actions (`.github/workflows/ci.yml`) |
