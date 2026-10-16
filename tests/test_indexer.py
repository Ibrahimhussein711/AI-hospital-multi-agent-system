import pytest

from medical_rag.embedder import EMBEDDING_DIMENSION
from medical_rag.indexer import index_embedded_chunks
from medical_rag.vector_store import (
    COLLECTION_NAME,
    get_qdrant_client,
)


@pytest.fixture
def client(tmp_path):
    db = get_qdrant_client(tmp_path / "test_qdrant")
    try:
        yield db
    finally:
        db.close()


def make_chunk(number=1):
    return {
        "chunk_id": f"{number:064x}",
        "text": "Troponin results require clinical interpretation.",
        "source_id": "aha-acc-chest-pain-2021",
        "source": "aha_acc_chest_pain_2021.pdf",
        "source_title": "AHA/ACC Chest Pain Guideline",
        "source_url": "https://doi.org/10.1161/CIR.0000000000001029",
        "page": number,
        "chunk_index": 0,
        "organization": "AHA/ACC",
        "version": "2021",
        "clinical_topics": ["cardiology", "chest pain"],
        "embedding": [0.1] * EMBEDDING_DIMENSION,
    }


def test_index_medical_chunk(client):
    count = index_embedded_chunks(
        client,
        [make_chunk()],
    )

    assert count == 1
    assert client.collection_exists(COLLECTION_NAME)
    assert client.count(
        collection_name=COLLECTION_NAME,
        exact=True,
    ).count == 1


def test_preserve_medical_citations(client):
    index_embedded_chunks(client, [make_chunk()])

    points, _ = client.scroll(
        collection_name=COLLECTION_NAME,
        limit=10,
        with_payload=True,
    )

    assert len(points) == 1

    payload = points[0].payload

    assert payload["source_id"] == "aha-acc-chest-pain-2021"
    assert payload["page"] == 1
    assert payload["version"] == "2021"
    assert payload["source_url"].startswith("https://")
    assert "Troponin" in payload["text"]
    assert "embedding" not in payload


def test_indexing_is_idempotent(client):
    chunk = make_chunk()

    index_embedded_chunks(client, [chunk])
    index_embedded_chunks(client, [chunk])

    assert client.count(
        collection_name=COLLECTION_NAME,
        exact=True,
    ).count == 1


def test_batch_indexing(client):
    chunks = [make_chunk(i) for i in range(1, 4)]

    count = index_embedded_chunks(
        client,
        chunks,
        batch_size=1,
    )

    assert count == 3
    assert client.count(
        collection_name=COLLECTION_NAME,
        exact=True,
    ).count == 3


def test_reject_invalid_embedding(client):
    chunk = make_chunk()
    chunk["embedding"] = [0.1] * 100

    with pytest.raises(ValueError, match="dimension"):
        index_embedded_chunks(client, [chunk])

    assert not client.collection_exists(COLLECTION_NAME)


def test_reject_missing_metadata(client):
    chunk = make_chunk()
    del chunk["source_url"]

    with pytest.raises(ValueError, match="Missing field"):
        index_embedded_chunks(client, [chunk])


def test_reject_duplicate_chunk_ids(client):
    first = make_chunk(1)
    second = make_chunk(2)
    second["chunk_id"] = first["chunk_id"]

    with pytest.raises(ValueError, match="Duplicate chunk ID"):
        index_embedded_chunks(client, [first, second])

    assert not client.collection_exists(COLLECTION_NAME)


def test_invalid_batch_size(client):
    with pytest.raises(ValueError, match="positive"):
        index_embedded_chunks(
            client,
            [make_chunk()],
            batch_size=0,
        )