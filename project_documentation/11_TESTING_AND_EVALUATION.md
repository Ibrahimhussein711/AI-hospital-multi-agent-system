# 11 · Testing and Evaluation

## 1. Testing Methodology
Medora uses a multi-layered verification strategy:
1. **Isolated Unit & Integration Suite (`pytest`)**: Uses `tests/conftest.py` (`_isolated_env` autouse fixture) to force `DEMO_MODE=true`, `MEDGEMMA_BACKEND=demo`, `EMBEDDING_BACKEND=demo`, and a temporary per-test Qdrant directory so all 94 tests are deterministic and offline.
2. **Syntax & Build Verification**: `python -m compileall -q app scripts demo.py` and `npm run build` (`vite build`).
3. **CLI Workflow Smoke Test**: `python demo.py` (offline demo) and live Qdrant ingestion (`python scripts/ingest_kb.py`).
4. **Live API & Frontend E2E Testing**: Synthetic patient scenarios (normal, incomplete, high-risk PE escalation, invalid 422 payload, radiology X-ray/CT with Ollama `medgemma:4b`, and Qdrant unavailable failure injection).

## 2. Independent Automated Test Results
- **Command**: `pytest -v` (inside `medora-app`)
- **Result**: **94 passed, 0 failed, 0 skipped** in `7.66s` (isolated demo/mocked backends).
- **Coverage by Module**:
  - `test_api.py` (7), `test_clinical_scenarios.py` (4), `test_clinical_scores.py` (19), `test_clinical_verification.py` (11), `test_evaluator_regressions.py` (7), `test_lab.py` (9), `test_llm_payloads.py` (3), `test_radiology.py` (10), `test_rag.py` (9), `test_rag_shared.py` (2), `test_reasoning.py` (3), `test_triage.py` (8), `test_workflow.py` (2).

## 3. Clinical Accuracy Disclosure
**No validated clinical dataset or ground-truth diagnostic benchmark has been run on this prototype.** Consequently, clinical sensitivity, specificity, and diagnostic accuracy percentages are **not established** and must not be claimed.
