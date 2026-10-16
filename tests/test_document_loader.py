from pathlib import Path

import pymupdf
import pytest

from medical_rag.document_loader import load_pdf_pages


def test_load_pdf_pages(tmp_path: Path):
    pdf_path = tmp_path / "sample.pdf"

    with pymupdf.open() as document:
        for text in ["Chest pain", "Shortness of breath"]:
            page = document.new_page()
            page.insert_text((72, 72), text)

        document.save(pdf_path)

    results = load_pdf_pages(pdf_path)

    assert len(results) == 2
    assert results[0]["text"] == "Chest pain"
    assert results[0]["source"] == "sample.pdf"
    assert results[0]["page"] == 1
    assert results[1]["page"] == 2


def test_missing_pdf(tmp_path: Path):
    with pytest.raises(FileNotFoundError):
        load_pdf_pages(tmp_path / "missing.pdf")


def test_empty_pdf(tmp_path: Path):
    pdf_path = tmp_path / "empty.pdf"

    with pymupdf.open() as document:
        document.new_page()
        document.save(pdf_path)

    with pytest.raises(ValueError, match="No extractable text"):
        load_pdf_pages(pdf_path)