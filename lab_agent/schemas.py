from __future__ import annotations
from enum import Enum
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, StrictFloat

class StrictOutputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")

class LabInput(BaseModel):
    tests: dict[str, StrictFloat]

class Abnormality(str, Enum):
    NORMAL = "normal"
    LOW = "low"
    HIGH = "high"
    UNKNOWN = "unknown"

class Severity(str, Enum):
    SLIGHT = "slight"
    MILD = "mild"
    MODERATE = "moderate"
    MARKED = "marked"
    UNDETERMINED = "undetermined"

class Confidence(str, Enum):
    HIGH = "high"
    MODERATE = "moderate"
    LOW = "low"

class ClinicalPattern(BaseModel):
    pattern: str
    interpretation: str

class AbnormalValue(BaseModel):
    test_name: str
    value: float
    reference_range: str
    significance: str = ""
    # Additive fields retain the original four-field contract for callers that
    # construct AbnormalValue directly, while exposing richer analysis output.
    unit: Optional[str] = None
    status: Abnormality = Abnormality.UNKNOWN
    degree_of_deviation: Severity = Severity.UNDETERMINED
    severity: Severity = Severity.UNDETERMINED
    finding: str = "Laboratory abnormality"
    context_required: bool = False
    missing_context: list[str] = Field(default_factory=list)
    confidence: Confidence = Confidence.LOW

class LabOutput(StrictOutputModel):
    abnormal_values: list[AbnormalValue] = Field(default_factory=list)
    summary: str = ""
    clinical_patterns: list[ClinicalPattern] = Field(default_factory=list)
    clinical_findings: list[str] = Field(default_factory=list)
    missing_context: list[str] = Field(default_factory=list)

class NormalizedResult(BaseModel):
    original_name: str
    test_name: str
    original_value: float
    normalized_value: float
    unit: Optional[str] = None
    reference_range: str = "unavailable"
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None
    status: Abnormality
