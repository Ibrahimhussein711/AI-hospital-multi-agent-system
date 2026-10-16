import pytest
from pydantic import ValidationError

from medical_rag.source_registry import MedicalSource


def valid_source_data():
    return {
        "source_id": "nice-guideline-001",
        "title": "Example Clinical Guideline",
        "organization": "NICE",
        "source_url": "https://www.nice.org.uk/guidance",
        "document_type": "clinical_guideline",
        "local_filename": "example_guideline.pdf",
        "publication_date": "2025-01-10",
        "last_reviewed_date": "2025-06-15",
        "retrieved_date": "2026-10-16",
        "version": "1.0",
        "language": "en",
        "jurisdiction": "UK",
        "clinical_topics": ["cardiology"],
        "sha256": "a" * 64,
        "license_note": "Example metadata for testing",
    }


def test_valid_medical_source():
    source = MedicalSource(**valid_source_data())

    assert source.source_id == "nice-guideline-001"
    assert source.organization == "NICE"
    assert source.document_type == "clinical_guideline"
    assert source.local_filename == "example_guideline.pdf"


def test_reject_http_url():
    data = valid_source_data()
    data["source_url"] = "http://example.com/document"

    with pytest.raises(ValidationError):
        MedicalSource(**data)


def test_reject_non_pdf_file():
    data = valid_source_data()
    data["local_filename"] = "guideline.txt"

    with pytest.raises(ValidationError):
        MedicalSource(**data)


def test_reject_path_traversal():
    data = valid_source_data()
    data["local_filename"] = "../private.pdf"

    with pytest.raises(ValidationError):
        MedicalSource(**data)


def test_reject_invalid_sha256():
    data = valid_source_data()
    data["sha256"] = "invalid-checksum"

    with pytest.raises(ValidationError):
        MedicalSource(**data)


def test_reject_unsupported_document_type():
    data = valid_source_data()
    data["document_type"] = "random_website"

    with pytest.raises(ValidationError):
        MedicalSource(**data)