from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class RetrievedDocument(BaseModel):
    text: str
    source: str
    score: float
    metadata: dict[str, Any] = Field(default_factory=dict)


class MedicalRagResult(BaseModel):
    query: str
    documents: list[RetrievedDocument] = Field(default_factory=list)
    synthesis: str
