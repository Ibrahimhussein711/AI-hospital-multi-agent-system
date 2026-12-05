# 05 · RAG and Knowledge Base

## 1. Knowledge Base Structure & Provenance
`data/knowledge_base/` stores curated clinical guideline summaries organized by domain:
- `00_Source_Register/source_register.json`: Tracks 9 registered clinical documents with `document_id`, `relative_path`, `file_sha256`, `title`, `organization`, `condition`, `publication_date`, `version`, `document_type`, `allowed_agents`, `source_url`, and `governance_status`.
- `01_Guidelines/` (`ACS`, `PE`, `Sepsis`), `02_Risk_Scores/`, `03_Laboratory_Reference/`, `04_Radiology_Imaging/`, `05_CDS_Safety_and_Governance/`, `06_Reporting_Templates/`, plus `sample_clinical_notes.md`.

> [!NOTE]
> The knowledge base contains curated educational summaries rather than full copyrighted publisher texts.

## 2. Ingestion Pipeline (`app/rag/ingestion.py`)
1. Reads `.md`, `.txt`, and `.pdf` files recursively (excluding `00_Source_Register` and `99_Superseded_Archive`).
2. Loads `00_Source_Register/source_register.json` by traversing `kb_root` and its parent directories.
3. Attaches provenance metadata (`doc_id`, `issuing_organization`, `guideline_version`, `governance_status`, `condition`, `allowed_agents` normalized to both human and `*_agent` IDs, `document_sha256`, `source_url`).
4. Splits text using heading-aware chunking (`app/rag/chunking.py`, `rag_chunk_size=800`, `rag_chunk_overlap=120`).
5. Generates deterministic UUIDv5 point IDs (`uuid5(NAMESPACE_DNS, f"{source}:{chunk_index}")`) for idempotent upserts into Qdrant (`51` chunks across the repository KB files; `55` total points in the live `medora-qdrant` container).

## 3. Embeddings & Qdrant Store (`app/rag/embeddings.py`, `app/rag/qdrant_client.py`)
- **Embedders**: `DemoHashingEmbedder` (default 384-dim deterministic hashing-trick vectorizer) or `SentenceTransformersEmbedder` (`all-MiniLM-L6-v2` when `EMBEDDING_BACKEND=sentence_transformers`).
- **QdrantStore**: Supports remote Qdrant (`QDRANT_URL=http://medora-qdrant:6333`), in-memory (`:memory:`), or embedded local disk (`QDRANT_LOCAL_PATH`) with a process-wide client lock/registry (`_LOCAL_CLIENTS`) and `atexit` cleanup.

## 4. Retrieval & Citations (`app/rag/retriever.py`)
`MedicalRetriever.retrieve()` enforces `governance_status="approved"` and supports filtering by `condition` and `allowed_agent`. If a strict condition filter yields zero results, `MedicalRagAgent` falls back to a broad `governance_status="approved"` search. `FinalAgent` enriches `EvidenceRef` objects and SBAR `guideline_citations` from the retrieved metadata.
