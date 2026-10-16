import json
from pathlib import Path

import pymupdf
import pytest
from pydantic import ValidationError

from medical_rag.source_verifier import (
    compute_sha256,
    load_verified_sources,
)


@pytest.fixture
def sample_pdf(tmp_path: Path) -> Path:
    pdf_path = tmp_path / "guideline.pdf"

    with pymupdf.open() as document:
        page = document.new_page()
        page.insert_text(
            (72, 72),
            "Example medical guideline for testing.",
        )
        document.save(pdf_path)

    return pdf_path


def make_source(pdf_path, source_id="guideline-001"):
    return {
        "source_id": source_id,
        "title": "Example Medical Guideline",
        "organization": "Example Organization",
        "source_url": "https://example.org/guidelines",
        "document_type": "clinical_guideline",
        "local_filename": pdf_path.name,
        "retrieved_date": "2026-10-16",
        "sha256": compute_sha256(pdf_path),
        "license_note": "Test document only",
    }


def save_manifest(tmp_path, sources):
    manifest_path = tmp_path / "manifest.json"

    manifest_path.write_text(
        json.dumps({"sources": sources}),
        encoding="utf-8",
    )

    return manifest_path


def test_valid_source_verification(tmp_path, sample_pdf):
    source = make_source(sample_pdf)
    manifest = save_manifest(tmp_path, [source])

    verified = load_verified_sources(manifest, tmp_path)

    assert len(verified) == 1
    assert verified[0][0].source_id == "guideline-001"
    assert verified[0][1] == sample_pdf.resolve()


def test_detect_modified_pdf(tmp_path, sample_pdf):
    source = make_source(sample_pdf)
    manifest = save_manifest(tmp_path, [source])

    with sample_pdf.open("ab") as file:
        file.write(b"unauthorized modification")

    with pytest.raises(ValueError, match="SHA-256 mismatch"):
        load_verified_sources(manifest, tmp_path)


def test_missing_pdf(tmp_path, sample_pdf):
    source = make_source(sample_pdf)
    manifest = save_manifest(tmp_path, [source])

    sample_pdf.unlink()

    with pytest.raises(FileNotFoundError):
        load_verified_sources(manifest, tmp_path)


def test_duplicate_source_id(tmp_path, sample_pdf):
    second_pdf = tmp_path / "second.pdf"
    second_pdf.write_bytes(sample_pdf.read_bytes())

    sources = [
        make_source(sample_pdf),
        make_source(second_pdf),
    ]

    manifest = save_manifest(tmp_path, sources)

    with pytest.raises(ValueError, match="Duplicate source ID"):
        load_verified_sources(manifest, tmp_path)


def test_duplicate_filename(tmp_path, sample_pdf):
    sources = [
        make_source(sample_pdf, "guideline-001"),
        make_source(sample_pdf, "guideline-002"),
    ]

    manifest = save_manifest(tmp_path, sources)

    with pytest.raises(ValueError, match="Duplicate filename"):
        load_verified_sources(manifest, tmp_path)


def test_empty_manifest(tmp_path):
    manifest = save_manifest(tmp_path, [])

    with pytest.raises(ValueError, match="non-empty"):
        load_verified_sources(manifest, tmp_path)


def test_reject_invalid_source_metadata(tmp_path, sample_pdf):
    source = make_source(sample_pdf)
    source["source_url"] = "http://example.org/guidelines"

    manifest = save_manifest(tmp_path, [source])

    with pytest.raises(ValidationError):
        load_verified_sources(manifest, tmp_path)