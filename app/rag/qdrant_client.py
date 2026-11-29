"""
Qdrant wrapper.

`qdrant-client` supports an *embedded* local mode (`QdrantClient(path=...)`)
that persists to disk with no server process required — this is what makes
the RAG pipeline runnable with zero infrastructure by default. Setting
QDRANT_URL switches to a real Qdrant server/cluster (e.g. the one started
by docker-compose) with no other code changes.
"""

from __future__ import annotations

import atexit
import os
import threading
from typing import Any

from app.config import Settings
from app.logging_config import get_logger

logger = get_logger(__name__)

# Embedded (path-based) Qdrant takes an exclusive file lock on its storage
# folder, so only ONE QdrantClient per folder may exist in a process. The
# retriever, ingestion and upload route all build their own QdrantStore, so
# they must share the same underlying client instead of each opening the
# folder (the second open fails on the lock).
_LOCAL_CLIENTS: dict[str, Any] = {}
_LOCAL_CLIENTS_LOCK = threading.Lock()


@atexit.register
def _close_local_clients() -> None:
    # Close while the interpreter is still intact; otherwise QdrantClient's
    # __del__ runs during shutdown and prints an ImportError traceback.
    with _LOCAL_CLIENTS_LOCK:
        for client in _LOCAL_CLIENTS.values():
            try:
                client.close()
            except Exception:  # noqa: BLE001
                pass
        _LOCAL_CLIENTS.clear()


def _get_local_client(path: str):
    from qdrant_client import QdrantClient

    key = os.path.abspath(path)
    with _LOCAL_CLIENTS_LOCK:
        client = _LOCAL_CLIENTS.get(key)
        if client is None:
            logger.info("Using embedded local Qdrant store at %s", key)
            try:
                client = QdrantClient(path=key)
            except Exception as exc:
                # Usually another process (a second server, or
                # scripts/ingest_kb.py while the API is running) holds the
                # folder. Fail loudly: silently using an empty in-memory store
                # would make RAG return no evidence without any visible error.
                raise RuntimeError(
                    f"Could not open the local Qdrant store at {key}: {exc}. "
                    "Stop the other process using this folder, or set QDRANT_URL "
                    "to use a Qdrant server for concurrent access."
                ) from exc
            _LOCAL_CLIENTS[key] = client
        return client


class QdrantStore:
    def __init__(self, settings: Settings):
        from qdrant_client import QdrantClient
        from qdrant_client.http import models as qmodels

        self._qmodels = qmodels
        self._collection = settings.qdrant_collection
        self._dim = settings.embedding_dim

        if settings.qdrant_url:
            logger.info("Connecting to Qdrant server at %s", settings.qdrant_url)
            self._client = QdrantClient(url=settings.qdrant_url, api_key=settings.qdrant_api_key)
        elif settings.qdrant_local_path == ":memory:":
            logger.info("Using in-memory Qdrant store")
            self._client = QdrantClient(location=":memory:")
        else:
            self._client = _get_local_client(settings.qdrant_local_path)

        self._ensure_collection()

    def _ensure_collection(self) -> None:
        existing = {c.name for c in self._client.get_collections().collections}
        if self._collection not in existing:
            self._client.create_collection(
                collection_name=self._collection,
                vectors_config=self._qmodels.VectorParams(size=self._dim, distance=self._qmodels.Distance.COSINE),
            )
            logger.info("Created Qdrant collection '%s' (dim=%s)", self._collection, self._dim)

    def upsert(self, ids: list[str], vectors: list[list[float]], payloads: list[dict[str, Any]]) -> int:
        points = [
            self._qmodels.PointStruct(id=i, vector=v, payload=p)
            for i, v, p in zip(ids, vectors, payloads)
        ]
        self._client.upsert(collection_name=self._collection, points=points)
        return len(points)

    def search(self, query_vector: list[float], top_k: int = 5,
               metadata_filter: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        qfilter = None
        if metadata_filter:
            qfilter = self._qmodels.Filter(
                must=[self._qmodels.FieldCondition(key=k, match=self._qmodels.MatchValue(value=v))
                      for k, v in metadata_filter.items()]
            )
        if hasattr(self._client, "query_points"):
            res = self._client.query_points(
                collection_name=self._collection, query=query_vector, limit=top_k, query_filter=qfilter
            )
            hits = res.points
        else:
            hits = self._client.search(
                collection_name=self._collection, query_vector=query_vector, limit=top_k, query_filter=qfilter
            )
        return [
            {"text": h.payload.get("text", ""), "source": h.payload.get("source", "unknown"),
             "score": round(float(h.score), 4), "metadata": {k: v for k, v in h.payload.items() if k not in ("text",)}}
            for h in hits
        ]

    def count(self) -> int:
        return self._client.count(collection_name=self._collection, exact=True).count
