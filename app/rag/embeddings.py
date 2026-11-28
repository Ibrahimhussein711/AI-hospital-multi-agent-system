"""
Embedding backend abstraction.

Same pattern as the model clients: a real backend (sentence-transformers)
and a deterministic offline fallback so ingestion/retrieval work without
downloading a model or needing network access. The demo embedder is a
hashing-trick bag-of-words vectorizer — not semantically strong, but
stable, fast, dependency-free, and good enough to demonstrate the full
ingest -> embed -> store -> retrieve pipeline end-to-end.
"""

from __future__ import annotations

import hashlib
import math
import re
from abc import ABC, abstractmethod

from app.config import Settings


class EmbeddingBackend(ABC):
    dim: int

    @abstractmethod
    def embed(self, texts: list[str]) -> list[list[float]]:
        ...

    def embed_one(self, text: str) -> list[float]:
        return self.embed([text])[0]


_TOKEN_RE = re.compile(r"[a-zA-Z0-9]+")


class DemoHashingEmbedder(EmbeddingBackend):
    """Deterministic hashing-trick embedder (no model download needed)."""

    def __init__(self, dim: int = 384):
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._embed_one(t) for t in texts]

    def _embed_one(self, text: str) -> list[float]:
        vec = [0.0] * self.dim
        tokens = _TOKEN_RE.findall(text.lower())
        if not tokens:
            return vec
        for token in tokens:
            h = int(hashlib.sha256(token.encode("utf-8")).hexdigest(), 16)
            idx = h % self.dim
            sign = 1.0 if (h // self.dim) % 2 == 0 else -1.0
            vec[idx] += sign
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]


class SentenceTransformersEmbedder(EmbeddingBackend):
    def __init__(self, model_id: str, dim: int):
        try:
            from sentence_transformers import SentenceTransformer
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is not installed. `pip install sentence-transformers` "
                "or set EMBEDDING_BACKEND=demo."
            ) from exc
        self._model = SentenceTransformer(model_id)
        self.dim = dim

    def embed(self, texts: list[str]) -> list[list[float]]:
        return self._model.encode(texts, normalize_embeddings=True).tolist()


def build_embedder(settings: Settings) -> EmbeddingBackend:
    if settings.embedding_backend == "sentence_transformers":
        try:
            return SentenceTransformersEmbedder(settings.embedding_model_id, settings.embedding_dim)
        except RuntimeError:
            pass
    return DemoHashingEmbedder(dim=settings.embedding_dim)
