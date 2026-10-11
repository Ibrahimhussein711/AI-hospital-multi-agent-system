from __future__ import annotations
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, ConfigDict, Field


class StrictOutputModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LabInput(BaseModel):
    # Numeric, qualitative, semi-quantitative, and structured result payloads
    # are accepted; integrity validation remains in parser.py.
    tests: dict[str, Any]


class Abnormality(str, Enum):
    NORMAL = "normal"
    LOW = "low"
    HIGH = "high"
    # Categorical result that differs from the expected state (positive,
    # detected, resistant, present, ...). Never reported as "high"/"low".
    ABNORMAL = "abnormal"
    # Patient-characteristic tests (ABO group, RhD) have no normal/abnormal.
    INFORMATIONAL = "informational"
    UNKNOWN = "unknown"


class Severity(str, Enum):
    SLIGHT = "slight"
    MILD = "mild"
    MODERATE = "moderate"
    SEVERE = "severe"
    CRITICAL = "critical"
    # Retained for callers using the previous schema.
    MARKED = "marked"
    # Categorical results (positive/negative, detected/not detected ...) have
    # no graded deviation; their clinical weight is in ``action_priority``.
    NOT_APPLICABLE = "not_applicable"
    # Only used when grading is impossible: no reference range, or the value
    # is physiologically implausible and must be verified first.
    UNDETERMINED = "undetermined"


class Confidence(str, Enum):
    HIGH = "high"
    MODERATE = "moderate"
    LOW = "low"


class ClinicalPattern(BaseModel):
    pattern: str
    interpretation: str
    supporting_tests: list[str] = Field(default_factory=list)
    possible_causes: list[str] = Field(default_factory=list)
    confidence: Confidence = Confidence.MODERATE
    urgency: str = "routine"  # routine | prompt | urgent
    suggested_correlation: list[str] = Field(default_factory=list)


class AbnormalValue(BaseModel):
    test_name: str
    value: Any
    reference_range: str
    significance: str = ""
    # Additive fields retain the original four-field contract for callers that
    # construct AbnormalValue directly, while exposing richer analysis output.
    unit: Optional[str] = None
    status: Abnormality = Abnormality.UNKNOWN
    degree_of_deviation: Severity = Severity.UNDETERMINED
    severity: Severity = Severity.UNDETERMINED
    severity_basis: str = ""
    finding: str = "Laboratory abnormality"
    context_required: bool = False
    missing_context: list[str] = Field(default_factory=list)
    urgent_action_required: bool = False
    criticality_reason: str = ""
    confidence: Confidence = Confidence.LOW
    confidence_rationale: list[str] = Field(default_factory=list)
    canonical_test_name: Optional[str] = None
    category: Optional[str] = None
    specimen_type: Optional[str] = None
    result_type: str = "numeric"
    result_state: Optional[str] = None
    criticality_status: str = "no_rule_configured"
    critical_rule_id: Optional[str] = None
    action_priority: str = "routine"  # routine | prompt | urgent | critical
    reference_range_source: str = "laboratory supplied"
    possible_causes: list[str] = Field(default_factory=list)
    suggested_followup: list[str] = Field(default_factory=list)
    data_quality_flags: list[str] = Field(default_factory=list)
    interpretation_limitations: list[str] = Field(default_factory=list)
    model_commentary: Optional[str] = None


class UnknownResult(BaseModel):
    test_name: str
    value: Any
    result_type: str = "unknown"
    reason: str
    canonical_test_name: Optional[str] = None
    category: Optional[str] = None
    criticality_status: str = "no_rule_configured"


class InformationalResult(BaseModel):
    test_name: str
    value: Any
    note: str
    category: Optional[str] = None


class CriticalAuditEntry(BaseModel):
    """One row per supplied test that has a configured critical-value rule."""
    test_name: str
    value: Any
    unit: Optional[str] = None
    criticality_status: str
    rule_id: Optional[str] = None
    detail: str = ""


class LabOutput(StrictOutputModel):
    abnormal_values: list[AbnormalValue] = Field(default_factory=list)
    summary: str = ""
    clinical_patterns: list[ClinicalPattern] = Field(default_factory=list)
    clinical_findings: list[str] = Field(default_factory=list)
    missing_context: list[str] = Field(default_factory=list)
    recommended_followup_tests: list[str] = Field(default_factory=list)
    critical_results: list[str] = Field(default_factory=list)
    urgent_results: list[str] = Field(default_factory=list)
    data_quality_flags: list[str] = Field(default_factory=list)
    unknown_results: list[UnknownResult] = Field(default_factory=list)
    informational_results: list[InformationalResult] = Field(default_factory=list)
    critical_value_audit: list[CriticalAuditEntry] = Field(default_factory=list)


class NormalizedResult(BaseModel):
    original_name: str
    test_name: str
    original_value: Any
    normalized_value: Any
    unit: Optional[str] = None
    reference_range: str = "unavailable"
    lower_bound: Optional[float] = None
    upper_bound: Optional[float] = None
    status: Abnormality
    canonical_test_name: Optional[str] = None
    category: Optional[str] = None
    specimen_type: Optional[str] = None
    result_type: str = "numeric"
    result_state: Optional[str] = None
    expected_state: Optional[str] = None
    reference_range_source: str = "laboratory supplied"
