from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class UrgencyLevel(str, Enum):
    EMERGENCY = "emergency"
    URGENT = "urgent"
    NON_URGENT = "non_urgent"


class TriageResult(BaseModel):
    urgency: UrgencyLevel
    symptoms: list[str] = Field(default_factory=list)
    red_flags: list[str] = Field(default_factory=list)
    missing_information: list[str] = Field(default_factory=list)
    reasoning: str
    confidence: float = Field(ge=0.0, le=1.0)
