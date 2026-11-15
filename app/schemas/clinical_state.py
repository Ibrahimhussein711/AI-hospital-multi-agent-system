"""
The shared clinical workflow state (docs/architecture.md #9).

`ClinicalState` is the single object every LangGraph node reads from and
writes to. It intentionally stores agent outputs as plain dicts (the
serialized `AgentResult`) rather than living Pydantic objects, because
LangGraph state must stay JSON-serializable for checkpointing/streaming.
"""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict
from uuid import uuid4

from pydantic import BaseModel, Field, field_validator


# ---------------------------------------------------------------------------
# Patient input
# ---------------------------------------------------------------------------

class VitalSigns(BaseModel):
    heart_rate: float | None = Field(default=None, ge=0, le=300)
    blood_pressure: str | None = None
    temperature: float | None = Field(default=None, ge=25.0, le=45.0, description="Celsius")
    oxygen_saturation: float | None = Field(default=None, ge=0, le=100)
    respiratory_rate: float | None = Field(default=None, ge=0, le=100)


class LabResultInput(BaseModel):
    test: str
    value: float | None = None
    unit: str | None = None
    reference_range: str | None = None
    raw_value: str | None = None  # used when value can't be parsed as a float


class PatientInput(BaseModel):
    case_id: str = Field(default_factory=lambda: f"case_{uuid4().hex[:10]}")
    age: int | None = Field(default=None, ge=0, le=130)
    sex: str | None = None
    symptoms: list[str] = Field(default_factory=list)
    duration: str | None = None
    medical_history: list[str] = Field(default_factory=list)
    medications: list[str] = Field(default_factory=list)
    allergies: list[str] = Field(default_factory=list)
    vital_signs: VitalSigns | None = None
    lab_results: list[LabResultInput] = Field(default_factory=list)
    has_imaging: bool = False
    imaging_modality: str | None = None
    free_text_notes: str | None = None

    @field_validator("symptoms")
    @classmethod
    def _strip_empty(cls, v: list[str]) -> list[str]:
        return [s.strip() for s in v if s and s.strip()]


# ---------------------------------------------------------------------------
# Shared LangGraph state
# ---------------------------------------------------------------------------

def _last_write_wins(_left: Any, right: Any) -> Any:
    """Reducer: the most recent node's write simply replaces the value.

    Used (instead of LangGraph's default append-only list reducer) for every
    field below because each field is owned by exactly one node/branch.
    """
    return right


class ClinicalState(TypedDict, total=False):
    case_id: str
    patient_data: dict[str, Any]

    # Raw image bytes are carried alongside (not inside) patient_data so
    # that patient_data itself stays trivially JSON-serializable for
    # logging/API responses; only the Radiology node reads these two keys.
    _image_bytes: bytes | None
    _image_content_type: str | None

    triage_result: Annotated[dict[str, Any] | None, _last_write_wins]
    lab_result: Annotated[dict[str, Any] | None, _last_write_wins]
    radiology_result: Annotated[dict[str, Any] | None, _last_write_wins]

    clinical_reasoning: Annotated[dict[str, Any] | None, _last_write_wins]
    rag_result: Annotated[dict[str, Any] | None, _last_write_wins]
    rag_context: Annotated[list[dict[str, Any]] | None, _last_write_wins]
    final_response: Annotated[dict[str, Any] | None, _last_write_wins]

    # Execution metadata used by the API/UI to render pipeline progress and
    # to keep an auditable trail of every step (docs/architecture.md #25).
    # `operator.add` (list concatenation) is required here — unlike the
    # single-writer fields above, triage/lab/radiology run concurrently in
    # the same LangGraph superstep and each appends its own trace/error
    # entries, so their writes must be merged rather than one overwriting
    # another.
    trace: Annotated[list[dict[str, Any]], operator.add]
    errors: Annotated[list[dict[str, Any]], operator.add]


def new_state(patient: PatientInput, image_bytes: bytes | None = None,
              image_content_type: str | None = None) -> ClinicalState:
    data = patient.model_dump(mode="json")
    return ClinicalState(
        case_id=patient.case_id,
        patient_data=data,
        _image_bytes=image_bytes,
        _image_content_type=image_content_type,
        triage_result=None,
        lab_result=None,
        radiology_result=None,
        clinical_reasoning=None,
        rag_result=None,
        rag_context=None,
        final_response=None,
        trace=[],
        errors=[],
    )
