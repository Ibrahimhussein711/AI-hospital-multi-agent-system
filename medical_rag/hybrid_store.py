from qdrant_client import QdrantClient, models

from medical_rag.embedder import (
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSION,
)
from medical_rag.sparse_embedder import SPARSE_MODEL


HYBRID_COLLECTION_NAME = (
    "medical_guidelines_hybrid_bge_small_en_v15_bm25"
)

DENSE_VECTOR_NAME = "dense"
SPARSE_VECTOR_NAME = "bm25"


def ensure_hybrid_collection(
    client: QdrantClient,
    collection_name: str = HYBRID_COLLECTION_NAME,
) -> None:
    """
    Create or validate a hybrid medical search collection.

    Store dense and BM25 sparse vectors separately,
    with model metadata to prevent incompatible indexing.
    """

    expected_metadata = {
        "dense_model": EMBEDDING_MODEL,
        "sparse_model": SPARSE_MODEL,
        "schema_version": "1",
    }

    if client.collection_exists(collection_name):
        info = client.get_collection(collection_name)

        dense_vectors = info.config.params.vectors
        sparse_vectors = info.config.params.sparse_vectors

        if not isinstance(dense_vectors, dict):
            raise ValueError(
                "Existing collection has invalid dense configuration"
            )

        dense_config = dense_vectors.get(DENSE_VECTOR_NAME)

        if (
            dense_config is None
            or dense_config.size != EMBEDDING_DIMENSION
            or dense_config.distance != models.Distance.COSINE
        ):
            raise ValueError(
                "Existing collection has incompatible dense vectors"
            )

        sparse_config = (
            sparse_vectors.get(SPARSE_VECTOR_NAME)
            if sparse_vectors else None
        )

        if (
            sparse_config is None
            or sparse_config.modifier != models.Modifier.IDF
        ):
            raise ValueError(
                "Existing collection has incompatible sparse vectors"
            )

        if info.config.metadata != expected_metadata:
            raise ValueError(
                "Existing collection has incompatible model metadata"
            )

        return

    client.create_collection(
        collection_name=collection_name,
        vectors_config={
            DENSE_VECTOR_NAME: models.VectorParams(
                size=EMBEDDING_DIMENSION,
                distance=models.Distance.COSINE,
            )
        },
        sparse_vectors_config={
            SPARSE_VECTOR_NAME: models.SparseVectorParams(
                modifier=models.Modifier.IDF,
            )
        },
        metadata=expected_metadata,
    )