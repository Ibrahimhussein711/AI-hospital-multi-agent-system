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

    def retrieve(self, query: str, top_k: int | None = None) -> list[dict[str, Any]]:
        if not query or not query.strip():
            return []
        vector = self._embedder.embed_one(query)
        results = self._store.search(vector, top_k=top_k or self._settings.rag_top_k)
        logger.info("RAG retrieval returned %s document(s) for query of length %s", len(results), len(query))
        return results

    def knowledge_base_size(self) -> int:
        return self._store.count()


@lru_cache
def get_retriever() -> MedicalRetriever:
    return MedicalRetriever()
