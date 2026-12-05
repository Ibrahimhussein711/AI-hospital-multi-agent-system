# 13 · Known Limitations

1. **Prototype Status — Not Clinically Validated**: Medora is not FDA-cleared, CE-marked, or clinically validated on patient cohorts. Clinical accuracy metrics have not been established.
2. **Curated Guideline Summaries**: `data/knowledge_base/` contains educational guideline summaries (`00_Source_Register/source_register.json`), not full copyrighted publisher texts.
3. **Default Lexical Embeddings**: `EMBEDDING_BACKEND=demo` uses `DemoHashingEmbedder` (bag-of-words hashing). Dense semantic retrieval requires `EMBEDDING_BACKEND=sentence_transformers` (`all-MiniLM-L6-v2`).
4. **CPU Latency for Local Vision**: On CPU-only hardware, `medgemma:4b` via Ollama takes ~40–140 seconds per image (especially on cold load). If it times out (`240s`), `RadiologyAgent` falls back to metadata-only text.
5. **Groq Free-Tier Token Quotas**: Groq on-demand limits (`1000 OTPM` per model) can trigger HTTP `429` under rapid consecutive requests, causing transparent fallback to deterministic templates.
6. **Single-Process Rate Limiter**: `app/main.py` stores sliding-window timestamps in process memory (pruned at 2,048 clients); multi-worker deployments require Redis.
7. **Legacy `schemas/` Folder**: Top-level `schemas/patient.py` remains only for legacy fixtures in `tests/conftest.py`.
