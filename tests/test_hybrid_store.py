import pytest
from qdrant_client import models

from medical_rag.hybrid_store import (
    HYBRID_COLLECTION_NAME,
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
    ensure_hybrid_collection,
)
from medical_rag.embedder import (
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSION,
)
from medical_rag.sparse_embedder import SPARSE_MODEL
from medical_rag.vector_store import get_qdrant_client


@pytest.fixture
def client(tmp_path):
    db = get_qdrant_client(tmp_path / "hybrid_db")
    try:
        yield db
    finally:
        db.close()


def expected_metadata():
    return {
        "dense_model": EMBEDDING_MODEL,
        "sparse_model": SPARSE_MODEL,
        "schema_version": "1",
    }


def test_create_hybrid_collection(client):
    ensure_hybrid_collection(client)

    assert client.collection_exists(HYBRID_COLLECTION_NAME)

    info = client.get_collection(HYBRID_COLLECTION_NAME)

    dense = info.config.params.vectors[DENSE_VECTOR_NAME]
    sparse = info.config.params.sparse_vectors[SPARSE_VECTOR_NAME]

    assert dense.size == EMBEDDING_DIMENSION
    assert dense.distance == models.Distance.COSINE
    assert sparse.modifier == models.Modifier.IDF
    assert info.config.metadata == expected_metadata()


def test_hybrid_collection_idempotent(client):
    ensure_hybrid_collection(client)
    ensure_hybrid_collection(client)

    assert client.collection_exists(HYBRID_COLLECTION_NAME)


def test_reject_wrong_dense_dimension(client):
    client.create_collection(
        collection_name=HYBRID_COLLECTION_NAME,
        vectors_config={
            DENSE_VECTOR_NAME: models.VectorParams(
                size=768,
                distance=models.Distance.COSINE,
            )
        },
        sparse_vectors_config={
            SPARSE_VECTOR_NAME: models.SparseVectorParams(
                modifier=models.Modifier.IDF,
            )
        },
        metadata=expected_metadata(),
    )

    with pytest.raises(ValueError, match="dense vectors"):
        ensure_hybrid_collection(client)


def test_reject_wrong_distance_metric(client):
    client.create_collection(
        collection_name=HYBRID_COLLECTION_NAME,
        vectors_config={
            DENSE_VECTOR_NAME: models.VectorParams(
                size=EMBEDDING_DIMENSION,
                distance=models.Distance.DOT,
            )
        },
        sparse_vectors_config={
            SPARSE_VECTOR_NAME: models.SparseVectorParams(
                modifier=models.Modifier.IDF,
            )
        },
        metadata=expected_metadata(),
    )

    with pytest.raises(ValueError, match="dense vectors"):
        ensure_hybrid_collection(client)


def test_reject_missing_sparse_idf(client):
    client.create_collection(
        collection_name=HYBRID_COLLECTION_NAME,
        vectors_config={
            DENSE_VECTOR_NAME: models.VectorParams(
                size=EMBEDDING_DIMENSION,
                distance=models.Distance.COSINE,
            )
        },
        sparse_vectors_config={
            SPARSE_VECTOR_NAME: models.SparseVectorParams()
        },
        metadata=expected_metadata(),
    )

    with pytest.raises(ValueError, match="sparse vectors"):
        ensure_hybrid_collection(client)


def test_reject_wrong_model_metadata(client):
    client.create_collection(
        collection_name=HYBRID_COLLECTION_NAME,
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
        metadata={
            "dense_model": "different-model",
            "sparse_model": SPARSE_MODEL,
            "schema_version": "1",
        },
    )

    with pytest.raises(ValueError, match="model metadata"):
        ensure_hybrid_collection(client)


def test_hybrid_collection_persistence(tmp_path):
    path = tmp_path / "persistent_hybrid"

    first = get_qdrant_client(path)
    try:
        ensure_hybrid_collection(first)
    finally:
        first.close()

    second = get_qdrant_client(path)
    try:
        ensure_hybrid_collection(second)
        assert second.collection_exists(
            HYBRID_COLLECTION_NAME
        )
    finally:
        second.close()