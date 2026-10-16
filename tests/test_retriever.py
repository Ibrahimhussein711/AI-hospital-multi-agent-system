import uuid

import pytest
from qdrant_client import models

from medical_rag import retriever
from medical_rag.vector_store import (
    get_qdrant_client,
    ensure_collection,
    COLLECTION_NAME,
)


DIMENSION = 384


@pytest.fixture
def db(tmp_path, monkeypatch):
    client = get_qdrant_client(tmp_path / "search_db")
    ensure_collection(client)

    # Avoid downloading or running an embedding model in tests.
    monkeypatch.setattr(
        retriever,
        "embed_query",
        lambda query: [1.0] + [0.0] * (DIMENSION - 1),
    )

    try:
        yield client
    finally:
        client.close()


def add_medical_point(
    db,
    number,
    text,
    page,
    vector=None,
    include_url=True,
):
    payload = {
        "chunk_id": f"{number:064x}",
        "text": text,
        "source_id": "aha-acc-chest-pain-2021",
        "source": "aha_acc_chest_pain_2021.pdf",
        "page": page,
    }

    if include_url:
        payload["source_url"] = (
            "https://doi.org/10.1161/CIR.0000000000001029"
        )

    db.upsert(
        collection_name=COLLECTION_NAME,
        points=[
            models.PointStruct(
                id=str(uuid.UUID(int=number)),
                vector=vector or (
                    [1.0] + [0.0] * (DIMENSION - 1)
                ),
                payload=payload,
            )
        ],
        wait=True,
    )


def test_search_returns_source_grounded_evidence(db):
    add_medical_point(
        db,
        1,
        "Initial assessment of acute chest pain.",
        page=8,
    )

    results = retriever.search_medical_evidence(
        "Initial chest pain assessment",
        db,
        top_k=1,
    )

    assert len(results) == 1

    evidence = results[0]

    assert evidence["rank"] == 1
    assert evidence["page"] == 8
    assert evidence["source_id"] == "aha-acc-chest-pain-2021"
    assert evidence["source_url"].startswith("https://")
    assert "chest pain" in evidence["text"].lower()
    assert isinstance(evidence["relevance_score"], float)
    assert evidence["point_id"]


def test_top_k_limits_results(db):
    add_medical_point(db, 1, "Chest pain guideline", 3)
    add_medical_point(db, 2, "ECG evaluation", 8)

    results = retriever.search_medical_evidence(
        "chest pain",
        db,
        top_k=1,
    )

    assert len(results) == 1


def test_empty_collection_returns_no_evidence(db):
    results = retriever.search_medical_evidence(
        "Acute chest pain",
        db,
    )

    assert results == []


@pytest.mark.parametrize("query", ["", "   ", None])
def test_reject_invalid_query(db, query):
    with pytest.raises(ValueError, match="non-empty"):
        retriever.search_medical_evidence(query, db)


@pytest.mark.parametrize("top_k", [0, 51, True])
def test_reject_invalid_top_k(db, top_k):
    with pytest.raises(ValueError, match="top_k"):
        retriever.search_medical_evidence(
            "Chest pain",
            db,
            top_k=top_k,
        )


def test_reject_missing_citation_metadata(db):
    add_medical_point(
        db,
        1,
        "ECG assessment",
        page=8,
        include_url=False,
    )

    with pytest.raises(ValueError, match="missing metadata"):
        retriever.search_medical_evidence(
            "ECG assessment",
            db,
        )


def test_missing_collection(tmp_path):
    db = get_qdrant_client(tmp_path / "empty_db")

    try:
        with pytest.raises(ValueError, match="not found"):
            retriever.search_medical_evidence(
                "Chest pain",
                db,
            )
    finally:
        db.close()