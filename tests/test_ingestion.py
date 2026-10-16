import json
from pathlib import Path

import pymupdf
import pytest

from medical_rag.ingestion import prepare_medical_chunks
from medical_rag.source_verifier import compute_sha256


def create_medical_pdf(
    directory: Path,
    filename: str,
    text: str,
) -> Path:
    path = directory / filename

    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text((72, 72), text)
        document.save(path)

    return path


def create_source(path: Path, source_id: str) -> dict:
    return {
        "source_id": source_id,
        "title": f"Medical Guideline {source_id}",
        "organization": "Test Medical Organization",
        "source_url": "https://example.org/guidelines",
        "document_type": "clinical_guideline",
        "local_filename": path.name,
        "publication_date": "2025-01-01",
        "retrieved_date": "2026-10-16",
        "version": "1.0",
        "language": "en",
        "jurisdiction": "international",
        "clinical_topics": ["cardiology"],
        "sha256": compute_sha256(path),
        "license_note": "Synthetic test document",
    }


def save_manifest(directory: Path, sources: list) -> Path:
    path = directory / "manifest.json"

    path.write_text(
        json.dumps({"sources": sources}),
        encoding="utf-8",
    )

    return path


@pytest.fixture
def medical_dataset(tmp_path):
    pdf = create_medical_pdf(
        tmp_path,
        "cardiology.pdf",
        (
            "Chest pain assessment requires clinical evaluation.\n"
            "Troponin results require clinical interpretation.\n"
            "A twelve lead ECG provides cardiac information."
        ),
    )

    manifest = save_manifest(
        tmp_path,
        [create_source(pdf, "cardiology-001")],
    )

    return tmp_path, manifest, pdf


def test_medical_ingestion(medical_dataset):
    directory, manifest, _ = medical_dataset

    chunks = prepare_medical_chunks(
        manifest,
        directory,
        chunk_size=12,
        overlap=3,
    )

    assert len(chunks) > 0

    for chunk in chunks:
        assert chunk["text"]
        assert len(chunk["text"].split()) <= 12
        assert chunk["source_id"] == "cardiology-001"
        assert chunk["source"] == "cardiology.pdf"
        assert chunk["page"] == 1
        assert chunk["organization"] == (
            "Test Medical Organization"
        )
        assert chunk["source_url"].startswith("https://")
        assert len(chunk["chunk_id"]) == 64


def test_stable_chunk_ids(medical_dataset):
    directory, manifest, _ = medical_dataset

    first = prepare_medical_chunks(manifest, directory)
    second = prepare_medical_chunks(manifest, directory)

    assert [c["chunk_id"] for c in first] == [
        c["chunk_id"] for c in second
    ]


def test_multiple_medical_sources(medical_dataset):
    directory, _, first_pdf = medical_dataset

    second_pdf = create_medical_pdf(
        directory,
        "kidney.pdf",
        (
            "Kidney function assessment includes eGFR.\n"
            "Albuminuria provides additional clinical information."
        ),
    )

    manifest = save_manifest(
        directory,
        [
            create_source(first_pdf, "cardiology-001"),
            create_source(second_pdf, "kidney-001"),
        ],
    )

    chunks = prepare_medical_chunks(manifest, directory)

    source_ids = {chunk["source_id"] for chunk in chunks}

    assert source_ids == {
        "cardiology-001",
        "kidney-001",
    }

    chunk_ids = [chunk["chunk_id"] for chunk in chunks]
    assert len(chunk_ids) == len(set(chunk_ids))


def test_reject_modified_document(medical_dataset):
    directory, manifest, pdf = medical_dataset

    with pdf.open("ab") as file:
        file.write(b"modified document")

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        prepare_medical_chunks(manifest, directory)