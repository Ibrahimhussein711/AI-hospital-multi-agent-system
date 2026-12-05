# Setup and Usage Guide

## 1. Prerequisites
- **Python 3.11+** (tested on Python 3.12)
- **Node.js 18+ & npm** (only needed if rebuilding `frontend/dist`)
- **Docker & Docker Compose** (recommended for full-stack deployment with Qdrant + Nginx)
- **Optional External Services**:
  - **Groq API Key** (`GROQ_API_KEY`) for real LLM inference (`openai/gpt-oss-120b` + `qwen/qwen3.8-27b`)
  - **Ollama** (`http://localhost:11434`) with `medgemma:4b` pulled (`ollama pull medgemma:4b`) for real pixel-level radiology vision

---

## 2. Option A: Docker Compose (Recommended Full Stack)
1. Configure `.env` (optional — defaults to `DEMO_MODE=true` if `.env` is omitted; set `DEMO_MODE=false`, `MEDGEMMA_BACKEND=groq`, and `GROQ_API_KEY=...` for live LLM mode).
2. Start all services (`medora-frontend` on `:3000`, `medora-app` on `:8000`, `medora-qdrant` on `:6333`):
   ```bash
   docker-compose up -d --build
   ```
3. Verify health:
   ```bash
   curl http://localhost:8000/api/v1/health
   ```
4. Open the dashboard at **`http://localhost:3000`**.

---

## 3. Option B: Local Python Development (Zero-Setup Demo Mode)
```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python scripts/ingest_kb.py
uvicorn app.main:app --reload --port 8000
```
Open **`http://localhost:8000`** (FastAPI serves `frontend/dist`, `/assets`, and `/samples` directly) or **`http://localhost:8000/docs`** for OpenAPI/Swagger.

---

## 4. Option C: Standalone CLI Demo
```bash
python demo.py          # Offline deterministic demo backends
python demo.py --real   # Uses configured .env backends (Groq / Ollama / Qdrant)
```

---

## 5. Key Environment Variables (`.env.example`)
| Variable | Default | Description |
| --- | --- | --- |
| `DEMO_MODE` | `true` | `true` forces offline deterministic heuristics & skips Ollama vision |
| `MEDGEMMA_BACKEND` | `demo` | `demo`, `groq`, `ollama`, `huggingface_local`, `huggingface_api` |
| `GROQ_API_KEY` | *(empty)* | Groq API key for `GroqMedGemmaClient` and `GroqQwenClient` |
| `GROQ_MODEL` | `qwen/qwen3.8-27b` | Model used by `MedicalRagAgent` and `FinalAgent` |
| `GROQ_AGENT_MODEL` | *(empty)* | Optional separate model (e.g. `openai/gpt-oss-120b`) for `Triage`/`Lab`/`Reasoning` |
| `OLLAMA_BASE_URL` | `http://localhost:11434` | Ollama host (`http://host.docker.internal:11434` inside Docker) |
| `OLLAMA_RADIOLOGY_MODEL` | `medgemma:4b` | Multimodal Ollama model for `RadiologyAgent` |
| `QDRANT_URL` | *(empty)* | Remote Qdrant URL (`http://medora-qdrant:6333` in Docker); empty uses local disk |
| `API_KEY` | *(empty)* | If set, required via `X-API-Key` on all routes except `/api/v1/health` |
