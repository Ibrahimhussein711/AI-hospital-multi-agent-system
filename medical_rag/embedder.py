import math
from functools import lru_cache

from fastembed import TextEmbedding


EMBEDDING_MODEL = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIMENSION = 384


@lru_cache(maxsize=1)
def get_embedding_model() -> TextEmbedding:
    """Load the model once and reuse it."""
    return TextEmbedding(model_name=EMBEDDING_MODEL)


def validate_vector(vector) -> list[float]:
    """Validate embedding dimensions and numeric values."""
    values = [float(value) for value in vector]

    if len(values) != EMBEDDING_DIMENSION:
        raise ValueError("Unexpected embedding dimension")

    if not all(math.isfinite(value) for value in values):
        raise ValueError("Embedding contains invalid values")

    return values


def embed_chunks(chunks: list[dict]) -> list[dict]:
    """Embed medical passages while preserving citations."""
    if not chunks:
        return []

    texts = [chunk.get("text") for chunk in chunks]

    if any(
        not isinstance(text, str) or not text.strip()
        for text in texts
    ):
        raise ValueError("Every chunk must contain non-empty text")

    model = get_embedding_model()
    vectors = model.passage_embed(texts)

    results = []

    for chunk, vector in zip(chunks, vectors, strict=True):
        results.append({
            **chunk,
            "embedding": validate_vector(vector),
        })

    return results


def embed_query(query: str) -> list[float]:
    """Generate an embedding for a medical search query."""
    if not isinstance(query, str) or not query.strip():
        raise ValueError("Query must be non-empty")

    model = get_embedding_model()
    vector = next(model.query_embed(query))

    return validate_vector(vector)