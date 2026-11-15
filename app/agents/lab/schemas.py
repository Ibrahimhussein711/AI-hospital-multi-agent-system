from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class LabStatus(str, Enum):
    HIGH = "high"
    LOW = "low"
    NORMAL = "normal"
    UNKNOWN = "unknown"  # missing/invalid reference range or value


class LabFinding(BaseModel):
    test: str
    value: float | None = None
    unit: str | None = None
    status: LabStatus
    possible_significance: str | None = None


class LabResult(BaseModel):
    findings: list[LabFinding] = Field(default_factory=list)
    abnormal_count: int = 0
    interpretation: str
    confidence: float = Field(ge=0.0, le=1.0)
