from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.schemas.clinical_state import PatientInput


class CaseSubmission(BaseModel):
    """Body of POST /api/v1/cases when no image is attached (JSON path).

    When an image is attached, the same fields are sent as a `patient`
    form field (JSON-encoded string) alongside a multipart `image` file —
    see POST /api/v1/cases/with-image.
    """

    patient: PatientInput


class TraceEntry(BaseModel):
    node: str
    status: str
    duration_ms: float | None = None
    model_used: str | None = None


class CaseResponse(BaseModel):
    case_id: str
    triage_result: dict[str, Any] | None = None
    lab_result: dict[str, Any] | None = None
    radiology_result: dict[str, Any] | None = None
    clinical_reasoning: dict[str, Any] | None = None
    rag_result: dict[str, Any] | None = None
    final_response: dict[str, Any] | None = None
    trace: list[TraceEntry] = []
    errors: list[dict[str, Any]] = []


class HealthResponse(BaseModel):
    status: str
    demo_mode: bool
    medgemma_backend: str
    knowledge_base_documents: int | None = None
