from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, HttpUrl, field_validator


class MedicalSource(BaseModel):
    """Verified metadata for a medical reference document."""

    source_id: str = Field(min_length=3)
    title: str = Field(min_length=3)
    organization: str = Field(min_length=2)
    source_url: HttpUrl

    document_type: Literal[
        "clinical_guideline",
        "systematic_review",
        "medical_reference",
        "drug_label",
    ]

    local_filename: str
    publication_date: date | None = None
    last_reviewed_date: date | None = None
    retrieved_date: date

    version: str | None = None
    language: str = "en"
    jurisdiction: str = "international"
    clinical_topics: list[str] = Field(default_factory=list)

    sha256: str = Field(
        pattern=r"^[0-9a-fA-F]{64}$"
    )
    license_note: str = Field(min_length=3)

    @field_validator("local_filename")
    @classmethod
    def validate_pdf_filename(cls, filename: str) -> str:
        if (
            "/" in filename
            or "\\" in filename
            or not filename.lower().endswith(".pdf")
        ):
            raise ValueError(
                "local_filename must be a PDF filename"
            )

        return filename

    @field_validator("source_url")
    @classmethod
    def validate_source_url(cls, url: HttpUrl) -> HttpUrl:
        if url.scheme != "https":
            raise ValueError("Medical source URL must use HTTPS")

        return url