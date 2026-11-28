from __future__ import annotations

from functools import lru_cache
from typing import Any

from app.config import Settings, get_settings
from app.logging_config import get_logger
from app.rag.embeddings import build_embedder
from app.rag.qdrant_client import QdrantStore

logger = get_logger(__name__)


class MedicalRetriever:
    def __init__(self, settings: Settings | None = None):
        self._settings = settings or get_settings()
        self._embedder = build_embedder(self._settings)
        self._store = QdrantStore(self._settings)

    def retrieve(
        self,
        query: str,
        top_k: int | None = None,
        condition: str | None = None,
        allowed_agent: str | None = None,
        document_type: str | None = None,
        governance_status: str | None = "approved",
        metadata_filter: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve relevant knowledge chunks with clinical metadata and governance enforcement.

        Parameters:
            query: Clinical search query.
            top_k: Maximum chunks to return.
            condition: Medical condition filter (e.g. 'ACS', 'PE', 'Sepsis').
            allowed_agent: Agent scope filter (e.g. 'triage_agent', 'clinical_reasoning_agent').
            document_type: Guideline type filter (e.g. 'clinical_practice_guideline').
            governance_status: Only retrieve content with approved status (default: 'approved').
            metadata_filter: Additional custom metadata filters.
        """
        if not query or not query.strip():
            return []

        # Construct combined filter
        filters: dict[str, Any] = {}
        if governance_status:
            filters["governance_status"] = governance_status
        if condition:
            filters["condition"] = condition
        if allowed_agent:
            filters["allowed_agents"] = allowed_agent
        if document_type:
            filters["document_type"] = document_type
        if metadata_filter:
            filters.update(metadata_filter)

        vector = self._embedder.embed_one(query)
        results = self._store.search(
            vector,
            top_k=top_k or self._settings.rag_top_k,
            metadata_filter=filters if filters else None,
        )

        logger.info(
            "RAG retrieval returned %s chunk(s) for query of length %s (filters: %s)",
            len(results),
            len(query),
            filters,
        )
        return results

    def knowledge_base_size(self) -> int:
        return self._store.count()


@lru_cache
def get_retriever() -> MedicalRetriever:
    return MedicalRetriever()
