# Known Limitations & Operational Constraints

1. **Not a Medical Device**:
   - Medora is an investigational clinical decision-support prototype. Outputs are not clinically validated or FDA/CE-cleared diagnoses and require independent review by a qualified clinician.
2. **Knowledge Base Scope & Demo Embeddings**:
   - `data/knowledge_base/` contains curated educational guideline summaries, not full copyrighted publisher PDFs.
   - `EMBEDDING_BACKEND=demo` (default) uses a deterministic 384-dim hashing-trick vectorizer (`DemoHashingEmbedder`), which is lexical/fast rather than semantically deep. Set `EMBEDDING_BACKEND=sentence_transformers` (with `sentence-transformers` installed) for dense semantic retrieval.
3. **Radiology Vision Performance & Scope**:
   - Real pixel-level radiology analysis uses local Ollama (`medgemma:4b`) via `OLLAMA_BASE_URL`. On CPU-only hardware, cold model loading + inference can take ~40–140 seconds (images are resized to max `896px` and `keep_alive: "30m"` is configured).
   - If Ollama is unavailable or `DEMO_MODE=true`, `RadiologyAgent` falls back to metadata-only/placeholder output and clearly labels `model_used` accordingly.
   - DICOM (`image/dicom`) passes MIME validation, while Pillow pixel decoding/resizing applies to PNG/JPEG images.
4. **Groq Free-Tier Rate Limits**:
   - Groq's on-demand free tier enforces per-model Output Tokens Per Minute (OTPM) limits. Splitting `GROQ_AGENT_MODEL=openai/gpt-oss-120b` and `GROQ_MODEL=qwen/qwen3.8-27b` mitigates 429 errors; if a 429 still occurs, `GroqMedGemmaClient` and `GroqQwenClient` fall back immediately to deterministic templates and report the fallback in `model_used` (for `GroqMedGemmaClient`).
5. **In-Memory Rate Limiter**:
   - `app/main.py` uses a per-process sliding-window rate limiter (pruned at 2,048 tracked clients). Multi-worker production deployments should use an external store such as Redis.
6. **Legacy Top-Level `schemas/` Directory**:
   - `schemas/patient.py` remains solely for legacy fixtures in `tests/conftest.py`; all active runtime schemas live under `app/schemas/`.
