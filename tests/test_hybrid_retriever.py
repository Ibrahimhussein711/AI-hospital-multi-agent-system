import uuid

import pytest
from qdrant_client import models

from medical_rag import hybrid_retriever
from medical_rag.embedder import EMBEDDING_DIMENSION
from medical_rag.hybrid_store import (
    HYBRID_COLLECTION_NAME,
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
    ensure_hybrid_collection,
)
from medical_rag.vector_store import get_qdrant_client


@pytest.fixture
def client(tmp_path, monkeypatch):
    db = get_qdrant_client(tmp_path / "hybrid_search_test")
    ensure_hybrid_collection(db)

    monkeypatch.setattr(
        hybrid_retriever,
        "embed_query",
        lambda query: (
            [1.0] + [0.0] * (EMBEDDING_DIMENSION - 1)
        ),
    )

    monkeypatch.setattr(
        hybrid_retriever,
        "sparse_embed_query",
        lambda query: {
            "indices": [10, 25],
            "values": [1.0, 1.0],
        },
    )

    try:
        yield db
    finally:
        db.close()


def add_point(client, number=1, include_url=True):
    payload = {
        "chunk_id": f"{number:064x}",
        "text": "Initial assessment of acute chest pain using ECG.",
        "source_id": "aha-acc-chest-pain-2021",
        "source": "aha_acc_chest_pain_2021.pdf",
        "page": 8,
        "version": "2021",
    }

    if include_url:
        payload["source_url"] = (
            "https://doi.org/10.1161/CIR.0000000000001029"
        )

    client.upsert(
        collection_name=HYBRID_COLLECTION_NAME,
        points=[
            models.PointStruct(
                id=str(uuid.UUID(int=number)),
                vector={
                    DENSE_VECTOR_NAME: (
                        [1.0]
                        + [0.0] * (EMBEDDING_DIMENSION - 1)
                    ),
                    SPARSE_VECTOR_NAME: models.SparseVector(
                        indices=[10, 25],
                        values=[1.0, 1.0],
                    ),
                },
                payload=payload,
            )
        ],
        wait=True,
    )


def test_hybrid_search_returns_cited_evidence(client):
    add_point(client)

    results = hybrid_retriever.search_hybrid_medical_evidence(
        "Initial assessment of chest pain",
        client,
        top_k=1,
    )

    assert len(results) == 1

    result = results[0]

    assert result["rank"] == 1
    assert result["page"] == 8
    assert result["source_id"] == "aha-acc-chest-pain-2021"
    assert result["source_url"].startswith("https://")
    assert result["retrieval_method"] == "hybrid_rrf"
    assert isinstance(result["fusion_score"], float)
    assert result["point_id"]


def test_empty_collection(client):
    results = hybrid_retriever.search_hybrid_medical_evidence(
        "Chest pain assessment",
        client,
    )

    assert results == []


@pytest.mark.parametrize("query", ["", "   ", None])
def test_invalid_query(client, query):
    with pytest.raises(ValueError, match="non-empty"):
        hybrid_retriever.search_hybrid_medical_evidence(
            query, client
        )


@pytest.mark.parametrize("top_k", [0, 51, True])
def test_invalid_top_k(client, top_k):
    with pytest.raises(ValueError, match="top_k"):
        hybrid_retriever.search_hybrid_medical_evidence(
            "Chest pain", client, top_k=top_k
        )


@pytest.mark.parametrize("limit", [0, 1, False])
def test_invalid_candidate_limit(client, limit):
    with pytest.raises(ValueError, match="candidate_limit"):
        hybrid_retriever.search_hybrid_medical_evidence(
            "Chest pain",
            client,
            top_k=2,
            candidate_limit=limit,
        )


def test_missing_citation_metadata(client):
    add_point(client, include_url=False)

    with pytest.raises(ValueError, match="missing metadata"):
        hybrid_retriever.search_hybrid_medical_evidence(
            "Chest pain", client
        )


def test_missing_collection(tmp_path):
    db = get_qdrant_client(tmp_path / "missing_collection")

    try:
        with pytest.raises(ValueError, match="not found"):
            hybrid_retriever.search_hybrid_medical_evidence(
                "Chest pain", db
            )
    finally:
        db.close()

def add_typed_medical_points(client):
    """Insert different content types for retrieval testing."""

    content_types = [
        "clinical_recommendation",
        "clinical_table",
        "clinical_discussion",
        "bibliography",
        "administrative",
        "table_of_contents",
    ]

    for number, content_type in enumerate(
        content_types, start=1
    ):
        add_point(client, number=number)

        client.set_payload(
            collection_name=HYBRID_COLLECTION_NAME,
            payload={"content_type": content_type},
            points=[str(uuid.UUID(int=number))],
        )


def test_clinical_only_filters_nonclinical_content(client):
    add_typed_medical_points(client)

    results = hybrid_retriever.search_hybrid_medical_evidence(
        "Acute chest pain assessment",
        client,
        top_k=10,
        clinical_only=True,
    )

    returned_types = {
        result["content_type"] for result in results
    }

    assert len(results) == 3

    assert returned_types == {
        "clinical_recommendation",
        "clinical_table",
        "clinical_discussion",
    }


def test_full_search_preserves_all_content_types(client):
    add_typed_medical_points(client)

    results = hybrid_retriever.search_hybrid_medical_evidence(
        "Acute chest pain assessment",
        client,
        top_k=10,
        clinical_only=False,
    )

    assert len(results) == 6

    assert {
        result["content_type"] for result in results
    } == {
        "clinical_recommendation",
        "clinical_table",
        "clinical_discussion",
        "bibliography",
        "administrative",
        "table_of_contents",
    }


@pytest.mark.parametrize(
    "invalid_value",
    [None, 1, "True"],
)
def test_reject_invalid_clinical_only(client, invalid_value):
    with pytest.raises(
        ValueError,
        match="clinical_only",
    ):
        hybrid_retriever.search_hybrid_medical_evidence(
            "Chest pain",
            client,
            clinical_only=invalid_value,
        )