import pytest

from medical_rag.chunker import chunk_pages


def test_chunking_with_overlap():
    pages = [{
        "text": " ".join(f"word{i}" for i in range(10)),
        "source": "medical.pdf",
        "page": 1,
    }]

    chunks = chunk_pages(
        pages,
        chunk_size=5,
        overlap=2,
    )

    assert len(chunks) == 3

    assert chunks[0]["text"] == (
        "word0 word1 word2 word3 word4"
    )

    assert chunks[1]["text"] == (
        "word3 word4 word5 word6 word7"
    )

    assert chunks[2]["text"] == (
        "word6 word7 word8 word9"
    )


def test_chunk_metadata():
    pages = [{
        "text": "Chest pain and shortness of breath",
        "source": "guidelines.pdf",
        "page": 7,
    }]

    chunks = chunk_pages(pages)

    assert len(chunks) == 1
    assert chunks[0]["source"] == "guidelines.pdf"
    assert chunks[0]["page"] == 7
    assert chunks[0]["chunk_index"] == 0


def test_empty_pages():
    pages = [{
        "text": "",
        "source": "empty.pdf",
        "page": 1,
    }]

    assert chunk_pages(pages) == []


def test_invalid_parameters():
    with pytest.raises(ValueError):
        chunk_pages([], chunk_size=0)

    with pytest.raises(ValueError):
        chunk_pages([], chunk_size=5, overlap=5)

    with pytest.raises(ValueError):
        chunk_pages([], chunk_size=5, overlap=-1)