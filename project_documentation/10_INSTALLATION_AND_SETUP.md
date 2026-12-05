# 10 · Installation and Setup

## 1. Docker Compose Deployment (Recommended)
1. **Prerequisites**: Docker Desktop / Docker Engine + Compose v2.
2. **Optional `.env` Configuration**:
   - Without `.env`, `docker-compose.yml` defaults to `DEMO_MODE=true`, `MEDGEMMA_BACKEND=demo` (fully offline).
   - For **Live AI Mode**, configure `.env` with:
     - `DEMO_MODE=false`
     - `MEDGEMMA_BACKEND=groq`
     - `GROQ_API_KEY=<your-groq-api-key>`
     - `GROQ_MODEL=qwen/qwen3.8-27b`
     - `GROQ_AGENT_MODEL=openai/gpt-oss-120b`
3. **Optional Local Vision (`Ollama`)**:
   - Install Ollama on the host and run `ollama pull medgemma:4b`.
   - `docker-compose.yml` routes `medora-app` to `http://host.docker.internal:11434`.
4. **Start Stack**:
   ```bash
   docker-compose up -d --build
   ```
5. **Verify**:
   - UI: `http://localhost:3000`
   - API Health: `http://localhost:8000/api/v1/health`
   - Qdrant: `http://localhost:6333/collections/medical_knowledge`

## 2. Local Python Setup (Without Docker)
```bash
python -m venv .venv
# Windows PowerShell: .\.venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
python scripts/ingest_kb.py
uvicorn app.main:app --reload --port 8000
```

## 3. Rebuilding Frontend Assets
```bash
cd frontend
npm ci
npm run build
```
