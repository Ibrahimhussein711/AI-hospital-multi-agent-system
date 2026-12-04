# Medical RAG (Retrieval-Augmented Generation)

## Pipeline

```
document (.md/.txt/.pdf) → clean_text → chunk_text → embed → Qdrant upsert
query (from Clinical Reasoning) → embed → Qdrant search (top-k) → Qwen synthesis
```

## Components

- **`app/rag/chunking.py`** — a dependency-free character-window chunker
  with overlap, preferring to break on paragraph/sentence boundaries.
  Traded token-precision for zero tokenizer dependency; good enough for
  guideline-style prose documents.
- **`app/rag/embeddings.py`** — `DemoHashingEmbedder` (default; a
  deterministic hashing-trick bag-of-words vectorizer, no download
  required) or `SentenceTransformersEmbedder` (set
  `EMBEDDING_BACKEND=sentence_transformers` for real semantic embeddings).
- **`app/rag/qdrant_client.py`** — wraps `qdrant-client`. With
  `QDRANT_URL` unset, uses Qdrant's *embedded* local mode
  (`QdrantClient(path=...)`) — a real Qdrant instance persisted to a
  local folder, no server process. Set `QDRANT_URL` to point at a real
  server (e.g. the one in `docker-compose.yml`) or Qdrant Cloud.
- **`app/rag/ingestion.py`** — reads a file or directory, chunks, embeds,
  and upserts with a **deterministic ID** derived from
  `sha256(f"{filename}:{chunk_index}")`. Re-ingesting the same file
  therefore *overwrites* rather than duplicates — ingestion is
  idempotent.
- **`app/rag/retriever.py`** — the read path used by the Medical RAG
  agent at request time.

## Knowledge base

`data/knowledge_base/` ships a curated set of **summaries** covering ACS, PE,
sepsis, risk scores, laboratory references, radiology, reporting templates,
and CDS safety/governance. Each entry is tracked in
`00_Source_Register/source_register.json` with its title, organisation,
version, source URL, and SHA-256.

These are educational/demo summaries, **not** the publishers' full text and
**not** a substitute for licensed point-of-care resources or institutional
protocols. Verify them against the original source before any clinical use.

The RAG store is populated automatically at API startup when it is empty, or
manually with `python scripts/ingest_kb.py`. The API uses
`data/qdrant_local`; `python demo.py` uses `data/qdrant_local_demo` so the CLI
can run while the server is running.

## Ingesting your own documents

```bash
python scripts/ingest_kb.py data/knowledge_base       # re-ingest the sample set
python scripts/ingest_kb.py /path/to/your/guidelines  # ingest a custom directory or single file
```

Supported formats: `.md`, `.txt`, `.pdf` (via `pypdf`). Empty files are
skipped with a warning rather than aborting the whole batch; a file that
fails to parse is logged and skipped, not fatal to the run.

## Testing

`tests/test_rag.py` covers: basic chunking, chunking of empty text,
embedder determinism, end-to-end ingest→retrieve, an empty query
returning no results, and idempotent re-ingestion of the same document
(the case the plan calls out explicitly: "duplicate documents").
