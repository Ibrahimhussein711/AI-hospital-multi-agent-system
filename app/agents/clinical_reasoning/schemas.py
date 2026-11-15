from __future__ import annotations

from pydantic import BaseModel, Field


class ClinicalReasoningResult(BaseModel):
    key_findings: list[str] = Field(default_factory=list)
    supporting_evidence: list[str] = Field(default_factory=list)
    conflicting_information: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    clinical_reasoning: str
    confidence: float = Field(ge=0.0, le=1.0)
