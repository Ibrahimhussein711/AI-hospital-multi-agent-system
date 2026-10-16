import math

import pytest

from medical_rag import embedder


class FakeEmbeddingModel:
    """Fake model for fast, deterministic tests."""

    def passage_embed(self, texts):
        for _ in texts:
            yield [0.1] * 384

    def query_embed(self, query):
        yield [0.2] * 384


@pytest.fixture
def fake_model(monkeypatch):
    monkeypatch.setattr(
        embedder,
        "get_embedding_model",
        lambda: FakeEmbeddingModel(),
    )


def test_embed_medical_chunks(fake_model):
    chunks = [
        {
            "text": "Chest pain may indicate cardiac disease.",
            "source": "cardiology.pdf",
            "page": 3,
            "chunk_index": 0,
        },
        {
            "text": "Blood glucose is used in diabetes assessment.",
            "source": "diabetes.pdf",
            "page": 5,
            "chunk_index": 0,
        },
    ]

    results = embedder.embed_chunks(chunks)

    assert len(results) == 2

    for result in results:
        assert len(result["embedding"]) == 384

    assert results[0]["source"] == "cardiology.pdf"
    assert results[0]["page"] == 3
    assert results[1]["source"] == "diabetes.pdf"
    assert results[1]["page"] == 5


def test_embed_medical_query(fake_model):
    query = "What evidence supports diabetes?"

    vector = embedder.embed_query(query)

    assert len(vector) == 384
    assert all(isinstance(value, float) for value in vector)


def test_empty_chunks():
    assert embedder.embed_chunks([]) == []


def test_invalid_text():
    with pytest.raises(ValueError):
        embedder.embed_chunks([{"text": ""}])

    with pytest.raises(ValueError):
        embedder.embed_query("   ")


def test_invalid_embedding_dimension():
    with pytest.raises(ValueError):
        embedder.validate_vector([0.1] * 383)


def test_invalid_embedding_values():
    with pytest.raises(ValueError):
        embedder.validate_vector(
            [math.nan] * 384
        )