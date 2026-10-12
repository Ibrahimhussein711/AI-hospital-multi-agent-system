from __future__ import annotations

from pydantic import BaseModel, Field


class RadiologyResult(BaseModel):
    modality: str
    findings: list[str] = Field(default_factory=list)
    impression: str
    confidence: float = Field(ge=0.0, le=1.0)
    image_present: bool = True
