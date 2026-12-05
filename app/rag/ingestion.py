from __future__ import annotations

import json
import hashlib
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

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


def _load_source_register(kb_root: Path) -> dict[str, dict[str, Any]]:
    """Loads source register from 00_Source_Register/source_register.json if present."""
    register_path = kb_root / "00_Source_Register" / "source_register.json"
    if not register_path.is_file():
        for parent in [kb_root, *kb_root.parents]:
            for candidate in (
                parent / "00_Source_Register" / "source_register.json",
                parent / "data" / "knowledge_base" / "00_Source_Register" / "source_register.json",
            ):
                if candidate.is_file():
                    register_path = candidate
                    break
            if register_path.is_file():
                break

    if not register_path.is_file():
        logger.warning("Source register not found at %s", register_path)
        return {}

    try:
        data = json.loads(register_path.read_text(encoding="utf-8"))
        registry = {}
        for doc in data.get("documents", []):
            fname = doc.get("file_name", "")
            rel_path = doc.get("relative_path", "")
            doc_id = doc.get("doc_id") or doc.get("document_id", "")
            if fname:
                registry[fname] = doc
            if rel_path:
                registry[rel_path] = doc
                registry[Path(rel_path).name] = doc
            if doc_id:
                registry[doc_id] = doc
        logger.info("Loaded %d documents from source register (%s)", len(data.get("documents", [])), register_path)
        return registry
    except Exception as exc:
        logger.warning("Failed to load source register from %s: %s", register_path, exc)
        return {}


def ingest_path(
    path: str | Path,
    settings: Settings | None = None,
    *,
    return_total: bool = False,
) -> int | tuple[int, int]:
    """Ingest a single file or every supported file in a directory.

    Attaches source register metadata (issuing org, guideline version, SHA-256,
    governance status, allowed agents, condition) to every chunk payload.

    Returns the number of upserted chunks. When ``return_total`` is true,
    returns ``(upserted, total_in_collection)`` so callers can report an
    accurate collection size immediately after ingestion.
    """
    settings = settings or get_settings()
    embedder = build_embedder(settings)
    store = QdrantStore(settings)

    p = Path(path)
    register = _load_source_register(p if p.is_dir() else p.parent)

    files = [p] if p.is_file() else [
        f for f in p.rglob("*")
        if f.suffix.lower() in SUPPORTED_SUFFIXES | {".pdf"}
        and "00_Source_Register" not in str(f)
        and "99_Superseded_Archive" not in str(f)
    ]

    total_chunks = 0
    today_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    for file in files:
        try:
            text = _read_text(file)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Skipping %s — could not read: %s", file, exc)
            continue

        if not text or not text.strip():
            logger.warning("Skipping %s — empty content.", file)
            continue

        # Compute document-level SHA-256
        doc_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()

        # Match with source register entry
        reg_entry = register.get(file.name, {})
        raw_agents = reg_entry.get("allowed_agents") or ["triage_agent", "clinical_reasoning_agent", "final_synthesis_agent"]
        agent_aliases = {
            "triage": "triage_agent",
            "lab": "lab_agent",
            "radiology": "radiology_agent",
            "clinical reasoning": "clinical_reasoning_agent",
            "final synthesis": "final_synthesis_agent",
        }
        allowed_agents = list(dict.fromkeys(
            [agent_aliases.get(a.strip().lower(), a) for a in raw_agents] + list(raw_agents)
        ))
        pub_date = str(reg_entry.get("publication_date", ""))
        pub_year = reg_entry.get("publication_year") or (int(pub_date[:4]) if pub_date[:4].isdigit() else 2026)

        meta = {
            "source": file.name,
            "doc_id": reg_entry.get("doc_id") or reg_entry.get("document_id") or file.stem.upper(),
            "issuing_organization": reg_entry.get("issuing_organization") or reg_entry.get("organization") or "Medical Authority",
            "publication_year": pub_year,
            "guideline_version": reg_entry.get("guideline_version") or reg_entry.get("version") or "1.0",
            "governance_status": reg_entry.get("governance_status", "approved"),
            "condition": reg_entry.get("condition", "General"),
            "document_type": reg_entry.get("document_type", "reference"),
            "allowed_agents": allowed_agents,
            "source_url": reg_entry.get("source_url", ""),
            "document_sha256": reg_entry.get("sha256") or reg_entry.get("file_sha256") or doc_hash,
            "retrieval_date": today_iso,
        }

        chunks = chunk_text(
            text,
            chunk_size=settings.rag_chunk_size,
            overlap=settings.rag_chunk_overlap,
            metadata=meta,
        )
        if not chunks:
            continue

        vectors = embedder.embed([c.text for c in chunks])
        ids = [_deterministic_id(file.name, c.metadata.get("chunk_index", idx)) for idx, c in enumerate(chunks)]
        payloads = [{"text": c.text, **c.metadata} for c in chunks]

        n = store.upsert(ids, vectors, payloads)
        total_chunks += n
        logger.info("Ingested %s chunk(s) from %s (doc_id=%s, governance=%s)", n, file.name, meta["doc_id"], meta["governance_status"])

    if return_total:
        return total_chunks, store.count()
    return total_chunks


def _deterministic_id(source: str, chunk_index: int) -> str:
    # Deterministic UUID makes re-ingesting the same document idempotent
    return str(uuid.uuid5(uuid.NAMESPACE_DNS, f"{source}:{chunk_index}"))
