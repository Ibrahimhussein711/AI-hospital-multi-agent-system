import pytest
from qdrant_client import models

from medical_rag.embedder import EMBEDDING_DIMENSION
from medical_rag.vector_store import (
    COLLECTION_NAME,
    get_qdrant_client,
    ensure_collection,
)


@pytest.fixture
def client(tmp_path):
    """Create an isolated Qdrant database for each test."""
    db = get_qdrant_client(tmp_path / "qdrant")

    try:
        yield db
    finally:
        db.close()


def test_create_medical_collection(client):
    ensure_collection(client)

    assert client.collection_exists(COLLECTION_NAME)

    info = client.get_collection(COLLECTION_NAME)
    config = info.config.params.vectors

    assert isinstance(config, models.VectorParams)
    assert config.size == EMBEDDING_DIMENSION
    assert config.distance == models.Distance.COSINE


def test_collection_creation_is_idempotent(client):
    ensure_collection(client)
    ensure_collection(client)

    assert client.collection_exists(COLLECTION_NAME)


def test_reject_invalid_vector_size(client):
    with pytest.raises(ValueError, match="positive"):
        ensure_collection(client, vector_size=0)


def test_reject_embedding_dimension_mismatch(client):
    ensure_collection(client)

    with pytest.raises(ValueError, match="incompatible"):
        ensure_collection(client, vector_size=768)


def test_reject_incompatible_distance(client):
    client.create_collection(
        collection_name=COLLECTION_NAME,
        vectors_config=models.VectorParams(
            size=EMBEDDING_DIMENSION,
            distance=models.Distance.DOT,
        ),
    )

    with pytest.raises(ValueError, match="incompatible"):
        ensure_collection(client)


def test_database_persistence(tmp_path):
    storage_path = tmp_path / "persistent_qdrant"

    first_client = get_qdrant_client(storage_path)
    try:
        ensure_collection(first_client)
    finally:
        first_client.close()

    second_client = get_qdrant_client(storage_path)
    try:
        assert second_client.collection_exists(COLLECTION_NAME)
    finally:
        second_client.close()