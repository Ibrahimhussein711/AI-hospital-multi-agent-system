import math
from functools import lru_cache

from fastembed import SparseTextEmbedding


SPARSE_MODEL = "Qdrant/bm25"


@lru_cache(maxsize=1)
def get_sparse_model() -> SparseTextEmbedding:
    """Load and reuse the BM25 sparse embedding model."""
    return SparseTextEmbedding(
        model_name=SPARSE_MODEL,
        language="english",
    )


def validate_sparse_vector(vector) -> dict:
    """Validate sparse indices and weights."""
    indices = [int(i) for i in vector.indices]
    values = [float(v) for v in vector.values]

    if len(indices) != len(values):
        raise ValueError("Sparse indices and values mismatch")

    if any(i < 0 for i in indices):
        raise ValueError("Invalid sparse token index")

    if len(set(indices)) != len(indices):
        raise ValueError("Duplicate sparse token indices")

    if not all(math.isfinite(v) and v >= 0 for v in values):
        raise ValueError("Invalid sparse embedding weights")

    return {
        "indices": indices,
        "values": values,
    }


def sparse_embed_chunks(chunks: list[dict]) -> list[dict]:
    """Create BM25 vectors and preserve medical metadata."""
    if not chunks:
        return []

    texts = [chunk.get("text") for chunk in chunks]

    if any(
        not isinstance(text, str) or not text.strip()
        for text in texts
    ):
        raise ValueError("Every chunk must contain non-empty text")

    vectors = get_sparse_model().embed(texts)

    return [
        {
            **chunk,
            "sparse_embedding": validate_sparse_vector(vector),
        }
        for chunk, vector in zip(chunks, vectors, strict=True)
    ]


def sparse_embed_query(query: str) -> dict:
    """Create a BM25 vector for a medical search query."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must be non-empty")

    vector = next(get_sparse_model().query_embed(query))

    return validate_sparse_vector(vector)