import math
from types import SimpleNamespace

import pytest

from medical_rag import sparse_embedder


class FakeSparseModel:
    """Deterministic model for fast unit tests."""

    def embed(self, texts):
        for _ in texts:
            yield SimpleNamespace(
                indices=[10, 25],
                values=[1.2, 0.8],
            )

    def query_embed(self, query):
        yield SimpleNamespace(
            indices=[10, 25],
            values=[1.0, 0.5],
        )


@pytest.fixture
def fake_model(monkeypatch):
    monkeypatch.setattr(
        sparse_embedder,
        "get_sparse_model",
        lambda: FakeSparseModel(),
    )


def test_sparse_embed_medical_chunks(fake_model):
    chunks = [
        {
            "text": "High sensitivity troponin is used in cardiac evaluation.",
            "source": "cardiology.pdf",
            "page": 8,
        },
        {
            "text": "A 12-lead ECG is important in chest pain assessment.",
            "source": "cardiology.pdf",
            "page": 12,
        },
    ]

    results = sparse_embedder.sparse_embed_chunks(chunks)

    assert len(results) == 2

    for result in results:
        vector = result["sparse_embedding"]

        assert len(vector["indices"]) == len(vector["values"])
        assert len(vector["indices"]) > 0

    assert results[0]["source"] == "cardiology.pdf"
    assert results[0]["page"] == 8
    assert results[1]["page"] == 12


def test_sparse_embed_query(fake_model):
    vector = sparse_embedder.sparse_embed_query(
        "What is the role of troponin in acute chest pain?"
    )

    assert vector["indices"] == [10, 25]
    assert vector["values"] == [1.0, 0.5]


def test_empty_chunks():
    assert sparse_embedder.sparse_embed_chunks([]) == []


@pytest.mark.parametrize("text", ["", "   ", None])
def test_reject_invalid_chunk_text(text):
    with pytest.raises(ValueError, match="non-empty"):
        sparse_embedder.sparse_embed_chunks([
            {"text": text}
        ])


@pytest.mark.parametrize("query", ["", "   ", None])
def test_reject_invalid_query(query):
    with pytest.raises(ValueError, match="non-empty"):
        sparse_embedder.sparse_embed_query(query)


def test_reject_mismatched_vector_lengths():
    vector = SimpleNamespace(
        indices=[1, 2],
        values=[0.5],
    )

    with pytest.raises(ValueError, match="mismatch"):
        sparse_embedder.validate_sparse_vector(vector)


@pytest.mark.parametrize(
    "indices",
    [
        [-1, 2],
        [1, 1],
    ],
)
def test_reject_invalid_indices(indices):
    vector = SimpleNamespace(
        indices=indices,
        values=[0.5, 0.8],
    )

    with pytest.raises(ValueError):
        sparse_embedder.validate_sparse_vector(vector)


@pytest.mark.parametrize(
    "values",
    [
        [math.nan, 0.5],
        [math.inf, 0.5],
        [-0.1, 0.5],
    ],
)
def test_reject_invalid_weights(values):
    vector = SimpleNamespace(
        indices=[1, 2],
        values=values,
    )

    with pytest.raises(ValueError, match="weights"):
        sparse_embedder.validate_sparse_vector(vector)