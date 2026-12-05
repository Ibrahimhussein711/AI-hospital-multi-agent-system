# Testing Guide

## 1. Automated Test Suite (`pytest`)
All tests run in an isolated environment (`tests/conftest.py`) that forces `DEMO_MODE=true` and uses a temporary per-test Qdrant directory, so tests never require network access, Groq keys, or Ollama.

### Run Locally
```bash
pytest -v
```

### Run Inside Docker (`medora-app`)
(`.dockerignore` excludes `tests/` from the production image, so copy `tests/` in temporarily):
```bash
docker cp tests medora-app:/srv/app/tests
docker exec medora-app pytest -v
docker exec medora-app rm -rf /srv/app/tests
```

---

## 2. Test Coverage Breakdown
| Test File | Scope |
| --- | --- |
| `tests/test_api.py` | FastAPI `/health`, `/cases`, payload validation, `API_KEY` enforcement, KB upload limits |
| `tests/test_clinical_scores.py` | HEART, Wells PE, PERC, YEARS, age-adjusted D-dimer, 2026 AHA PE categories, qSOFA, SIRS, NEWS2, Sepsis-3, Septic Shock |
| `tests/test_clinical_verification.py` | Age boundary checks, expected discordance vs. contradiction, pathway-conditional missing data |
| `tests/test_evaluator_regressions.py` | Keyword boundary regressions, provisional vs. definitive PE category, infection criteria |
| `tests/test_clinical_scenarios.py` | End-to-end synthetic ACS, PE, Sepsis, and pediatric boundary scenarios |
| `tests/test_triage.py` | Triage urgency, red flags, missing info, malformed JSON, retry/error handling |
| `tests/test_lab.py` | Reference range classification, cardiac/PE/lactate markers, invalid inputs |
| `tests/test_radiology.py` | Image validation, MIME/format mismatch, size limits, vision client routing & fallback |
| `tests/test_rag.py` & `tests/test_rag_shared.py` | Chunking, demo embedder, idempotent ingestion, `source_register.json` provenance, governance filters |
| `tests/test_reasoning.py` | Multi-source synthesis, partial inputs, empty input error |
| `tests/test_llm_payloads.py` | Prompt compaction and Groq fallback reporting |
| `tests/test_workflow.py` | Full LangGraph workflow execution & trace invariants |

---

## 3. Syntax & Frontend Build Checks
```bash
python -m compileall -q app scripts demo.py
cd frontend && npm ci && npm run build
```
