from __future__ import annotations

from pydantic import BaseModel, Field


class RetrievedDocument(BaseModel):
    text: str
    source: str
    score: float


class MedicalRagResult(BaseModel):
    query: str
    documents: list[RetrievedDocument] = Field(default_factory=list)
    synthesis: str
