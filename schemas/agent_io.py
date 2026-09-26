"""
Agent Contracts.

These Pydantic models are THE stable interface between the Coordinator and
every Agent. Each of the other five team members implements a class that
returns one of these `*Output` models from its `run()` method, given the
matching `*Input` model. As long as they conform to these shapes, the
Coordinator never needs to change.

Every `*Output` model that can legitimately be "not run" also has a
corresponding `None` slot in the shared state (see state/schema.py) -- the
Coordinator treats "Agent was skipped" as different from "Agent failed".

Design note (Engineering Decision): the report describes a "Final Physician
Summary" as an output, not as a separate autonomous Agent that another
teammate builds -- section 9 of the report says the Coordinator itself
"يبني تقرير حالة نهائي منظم" (builds the final structured case report). We
still model it as a formal contract (`FinalSummaryInput` / `FinalSummary`)
and provide a swappable `MockFinalSummaryAgent`/builder function, so that if
the team later decides to extract this into its own LLM-backed Agent, no
Coordinator rewrite is needed.
"""

from __future__ import annotations

from enum import Enum
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class StrictOutputModel(BaseModel):
    """Base class for every Agent `*Output` model.

    `extra="forbid"` is what makes Step 12 / TEST 5 (invalid Agent output)
    meaningful: an Agent returning an unexpected shape (e.g. `{"wrong_field":
    "invalid"}`) must fail schema validation rather than silently validating
    with all-default values.
    """

    model_config = ConfigDict(extra="forbid")


# ---------------------------------------------------------------------------
# Triage Agent
# ---------------------------------------------------------------------------


class UrgencyLevel(str, Enum):
    LOW = "low"
    MODERATE = "moderate"
    HIGH = "high"
    CRITICAL = "critical"


class TriageInput(BaseModel):
    """Required: symptoms. Optional: vital signs, history."""

    symptoms: str
    vital_signs: Optional[dict] = None
    medical_history: Optional[str] = None


class TriageOutput(StrictOutputModel):
    urgency_level: UrgencyLevel
    structured_symptoms: list[str] = Field(default_factory=list)
    recommended_path: str = ""
    notes: str = ""


# ---------------------------------------------------------------------------
# Laboratory Analysis Agent
# ---------------------------------------------------------------------------


class LabInput(BaseModel):
    """Required: structured numeric test values."""

    tests: dict[str, float]


class AbnormalValue(BaseModel):
    test_name: str
    value: float
    reference_range: str
    significance: str = ""


class LabOutput(StrictOutputModel):
    abnormal_values: list[AbnormalValue] = Field(default_factory=list)
    summary: str = ""


# ---------------------------------------------------------------------------
# Radiology / Medical Imaging Agent
# ---------------------------------------------------------------------------


class RadiologyInput(BaseModel):
    """Required: image reference. This Agent is only ever called if an image
    is actually present (report + Step 8/Case B/C)."""

    image_reference: str
    modality: str = "x-ray"


class RadiologyOutput(StrictOutputModel):
    preliminary_findings: str
    confidence: float = Field(ge=0.0, le=1.0)
    regions_of_interest: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Clinical Reasoning Agent
# ---------------------------------------------------------------------------


class ClinicalReasoningInput(BaseModel):
    """Required: triage output. Optional: lab/radiology/rag outputs -- this
    Agent must degrade gracefully when some of these are missing
    (report: symptoms-only case)."""

    triage: TriageOutput
    lab: Optional[LabOutput] = None
    radiology: Optional[RadiologyOutput] = None
    rag_context: Optional[list[str]] = None


class DifferentialPossibility(BaseModel):
    condition: str
    confidence: float = Field(ge=0.0, le=1.0)
    supporting_evidence: list[str] = Field(default_factory=list)


class ClinicalReasoningOutput(StrictOutputModel):
    differential_possibilities: list[DifferentialPossibility] = Field(
        default_factory=list
    )
    uncertainty_notes: str = ""
    requires_rag_support: bool = False


# ---------------------------------------------------------------------------
# Medical RAG Agent
# ---------------------------------------------------------------------------


class RAGInput(BaseModel):
    """Required: query text built from symptoms + leading differential."""

    query: str


class CitedSnippet(BaseModel):
    text: str
    source: str


class RAGOutput(StrictOutputModel):
    cited_snippets: list[CitedSnippet] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Final Summary (built/orchestrated by the Coordinator -- see module docstring)
# ---------------------------------------------------------------------------


class FinalSummaryInput(BaseModel):
    triage: Optional[TriageOutput] = None
    lab: Optional[LabOutput] = None
    radiology: Optional[RadiologyOutput] = None
    clinical_reasoning: Optional[ClinicalReasoningOutput] = None
    rag: Optional[RAGOutput] = None
    conflicts: list[str] = Field(default_factory=list)


class FinalSummary(BaseModel):
    priority: UrgencyLevel
    findings: str
    differential_possibilities: list[DifferentialPossibility] = Field(
        default_factory=list
    )
    supporting_evidence: list[str] = Field(default_factory=list)
    medical_references: list[CitedSnippet] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    confidence_note: str = (
        "This is a decision-support recommendation only. "
        "The final clinical decision rests with the physician."
    )
