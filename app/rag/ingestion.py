from __future__ import annotations

import hashlib
from pathlib import Path

from app.config import Settings, get_settings
from app.logging_config import get_logger
from app.rag.chunking import chunk_text
from app.rag.embeddings import build_embedder
from app.rag.qdrant_client import QdrantStore

logger = get_logger(__name__)

SUPPORTED_SUFFIXES = {".md", ".txt"}


def _read_text(path: Path) -> str:
    if path.suffix.lower() == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError("`pip install pypdf` to ingest PDF sources.") from exc
        reader = PdfReader(str(path))
        return "\n\n".join(page.extract_text() or "" for page in reader.pages)
    return path.read_text(encoding="utf-8", errors="ignore")


def ingest_path(path: str | Path, settings: Settings | None = None) -> int:
    """Ingest a single file or every supported file in a directory.

    Returns the number of chunks upserted. Skips empty files, logs and
    continues on a per-file parse failure rather than aborting the whole
    batch (docs/rag.md #Testing: "duplicate documents" and general
    robustness expectations).
    """
    settings = settings or get_settings()
    embedder = build_embedder(settings)
    store = QdrantStore(settings)

    p = Path(path)
    files = [p] if p.is_file() else [f for f in p.rglob("*") if f.suffix.lower() in SUPPORTED_SUFFIXES | {".pdf"}]

    total_chunks = 0
    for file in files:
        try:
            text = _read_text(file)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Skipping %s — could not read: %s", file, exc)
            continue

        if not text or not text.strip():
            logger.warning("Skipping %s — empty content.", file)
            continue

        chunks = chunk_text(
            text, chunk_size=settings.rag_chunk_size, overlap=settings.rag_chunk_overlap,
            metadata={"source": file.name},
        )
        if not chunks:
            continue

        vectors = embedder.embed([c.text for c in chunks])
        ids = [_deterministic_id(file.name, c.metadata["chunk_index"]) for c in chunks]
        payloads = [{"text": c.text, "source": file.name, **c.metadata} for c in chunks]

        n = store.upsert(ids, vectors, payloads)
        total_chunks += n
        logger.info("Ingested %s chunk(s) from %s", n, file.name)

    return total_chunks


def _deterministic_id(source: str, chunk_index: int) -> str:
    # Deterministic IDs make re-ingesting the same document idempotent
    # (upsert overwrites rather than duplicates) instead of appending
    # duplicates on every ingestion run.
    digest = hashlib.sha256(f"{source}:{chunk_index}".encode("utf-8")).hexdigest()
    return digest[:32]
