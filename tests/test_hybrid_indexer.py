import pytest

from medical_rag import hybrid_indexer
from medical_rag.embedder import EMBEDDING_DIMENSION
from medical_rag.hybrid_store import (
    HYBRID_COLLECTION_NAME,
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
)
from medical_rag.vector_store import get_qdrant_client


@pytest.fixture
def client(tmp_path):
    db = get_qdrant_client(tmp_path / "hybrid_index_test")

    try:
        yield db
    finally:
        db.close()


@pytest.fixture(autouse=True)
def fake_embeddings(monkeypatch):
    """Avoid model downloads during unit tests."""

    def fake_dense(chunks):
        return [
            {
                **chunk,
                "embedding": (
                    [1.0] + [0.0] * (EMBEDDING_DIMENSION - 1)
                ),
            }
            for chunk in chunks
        ]

    def fake_sparse(chunks):
        return [
            {
                **chunk,
                "sparse_embedding": {
                    "indices": [10, 25],
                    "values": [1.0, 0.5],
                },
            }
            for chunk in chunks
        ]

    monkeypatch.setattr(
        hybrid_indexer, "embed_chunks", fake_dense
    )
    monkeypatch.setattr(
        hybrid_indexer, "sparse_embed_chunks", fake_sparse
    )


def make_chunk(number=1):
    return {
        "chunk_id": f"{number:064x}",
        "text": "Troponin and ECG are used in chest pain evaluation.",
        "source_id": "aha-acc-chest-pain-2021",
        "source": "aha_acc_chest_pain_2021.pdf",
        "source_url": (
            "https://doi.org/10.1161/CIR.0000000000001029"
        ),
        "page": number,
        "chunk_index": 0,
        "version": "2021",
        "clinical_topics": ["cardiology", "chest pain"],
    }


def stored_count(client):
    return client.count(
        collection_name=HYBRID_COLLECTION_NAME,
        exact=True,
    ).count


def test_index_hybrid_medical_chunk(client):
    count = hybrid_indexer.index_hybrid_chunks(
        client, [make_chunk()]
    )

    assert count == 1
    assert stored_count(client) == 1

    points, _ = client.scroll(
        collection_name=HYBRID_COLLECTION_NAME,
        limit=10,
        with_vectors=True,
        with_payload=True,
    )

    assert len(points) == 1
    assert DENSE_VECTOR_NAME in points[0].vector
    assert SPARSE_VECTOR_NAME in points[0].vector


def test_preserve_medical_citations(client):
    hybrid_indexer.index_hybrid_chunks(
        client, [make_chunk()]
    )

    points, _ = client.scroll(
        collection_name=HYBRID_COLLECTION_NAME,
        limit=10,
        with_payload=True,
    )

    payload = points[0].payload

    assert payload["source_id"] == "aha-acc-chest-pain-2021"
    assert payload["page"] == 1
    assert payload["version"] == "2021"
    assert payload["source_url"].startswith("https://")
    assert "Troponin" in payload["text"]
    assert "embedding" not in payload
    assert "sparse_embedding" not in payload


def test_hybrid_indexing_is_idempotent(client):
    chunk = make_chunk()

    hybrid_indexer.index_hybrid_chunks(client, [chunk])
    hybrid_indexer.index_hybrid_chunks(client, [chunk])

    assert stored_count(client) == 1


def test_hybrid_batch_indexing(client):
    chunks = [make_chunk(i) for i in range(1, 5)]

    count = hybrid_indexer.index_hybrid_chunks(
        client,
        chunks,
        batch_size=2,
    )

    assert count == 4
    assert stored_count(client) == 4


def test_reject_duplicate_chunk_ids(client):
    first = make_chunk(1)
    second = make_chunk(2)
    second["chunk_id"] = first["chunk_id"]

    with pytest.raises(ValueError, match="Duplicate"):
        hybrid_indexer.index_hybrid_chunks(
            client, [first, second]
        )

    assert not client.collection_exists(
        HYBRID_COLLECTION_NAME
    )


def test_reject_missing_source_metadata(client):
    chunk = make_chunk()
    del chunk["source_url"]

    with pytest.raises(ValueError, match="Missing field"):
        hybrid_indexer.index_hybrid_chunks(
            client, [chunk]
        )


def test_reject_invalid_page_number(client):
    chunk = make_chunk()
    chunk["page"] = -1

    with pytest.raises(ValueError, match="page"):
        hybrid_indexer.index_hybrid_chunks(
            client, [chunk]
        )


def test_reject_invalid_batch_size(client):
    with pytest.raises(ValueError, match="batch_size"):
        hybrid_indexer.index_hybrid_chunks(
            client,
            [make_chunk()],
            batch_size=0,
        )


def test_empty_chunks(client):
    count = hybrid_indexer.index_hybrid_chunks(
        client, []
    )

    assert count == 0
    assert not client.collection_exists(
        HYBRID_COLLECTION_NAME
    )


def test_rejects_incompatible_chunking_versions(monkeypatch):
    import pytest

    from medical_rag import hybrid_indexer
    from medical_rag.hybrid_store import (
        HYBRID_COLLECTION_NAME,
        HYBRID_V2_COLLECTION_NAME,
    )

    def sample_chunk(chunking_version=None):
        chunk = {
            "chunk_id": "test-medical-chunk",
            "text": "Clinical evidence about acute chest pain.",
            "source_id": "aha-acc-2021",
            "source": "guideline.pdf",
            "source_url": "https://example.org/guideline",
            "page": 1,
        }

        if chunking_version is not None:
            chunk["chunking_version"] = chunking_version

        return chunk

    def forbidden_qdrant_call(*args, **kwargs):
        raise AssertionError(
            "Qdrant must not be accessed for incompatible chunks"
        )

    monkeypatch.setattr(
        hybrid_indexer,
        "ensure_hybrid_collection",
        forbidden_qdrant_call,
    )

    # Reject V2 chunks in the original V1 collection.
    with pytest.raises(ValueError, match="chunking"):
        hybrid_indexer.index_hybrid_chunks(
            client=None,
            chunks=[sample_chunk("v2_section_aware")],
            collection_name=HYBRID_COLLECTION_NAME,
        )

    # Reject V1 chunks in the new V2 collection.
    with pytest.raises(ValueError, match="chunking"):
        hybrid_indexer.index_hybrid_chunks(
            client=None,
            chunks=[sample_chunk()],
            collection_name=HYBRID_V2_COLLECTION_NAME,
        )



import pytest

from medical_rag.hybrid_indexer import (
    validate_chunking_compatibility,
)

from medical_rag.hybrid_store import (
    HYBRID_COLLECTION_NAME,
    HYBRID_V2_COLLECTION_NAME,
    HYBRID_V24_COLLECTION_NAME,
)


@pytest.mark.parametrize(
    "collection_name,version,revision",
    [
        (
            HYBRID_V24_COLLECTION_NAME,
            "v2_section_aware",
            None,
        ),
        (
            HYBRID_V24_COLLECTION_NAME,
            "v1",
            None,
        ),
        (
            HYBRID_V2_COLLECTION_NAME,
            "v2_section_aware",
            "v2.4_toc_boundaries",
        ),
        (
            HYBRID_COLLECTION_NAME,
            "v2_section_aware",
            "v2.4_toc_boundaries",
        ),
    ],
)
def test_reject_incompatible_chunking_revisions(
    collection_name,
    version,
    revision,
):
    chunk = {
        "chunking_version": version,
    }

    if revision is not None:
        chunk["chunking_revision"] = revision

    with pytest.raises(ValueError, match="chunking"):
        validate_chunking_compatibility(
            [chunk],
            collection_name,
        )


def test_accept_valid_v24_chunking_revision():
    chunk = {
        "chunking_version": "v2_section_aware",
        "chunking_revision": "v2.4_toc_boundaries",
    }

    validate_chunking_compatibility(
        [chunk],
        HYBRID_V24_COLLECTION_NAME,
    )
