from __future__ import annotations

from typing import Any

from pydantic import BaseModel

from app.schemas.clinical_state import PatientInput


class CaseSubmission(BaseModel):
    """Body of POST /api/v1/cases when no image is attached (JSON path)."""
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
    deterministic_scores: dict[str, Any] | None = None
    discordance_analysis: dict[str, Any] | None = None
    missing_pathway_data: dict[str, Any] | None = None
    evidence_citations: list[dict[str, Any]] | None = None
    sbar_handoff: dict[str, Any] | None = None
    trace: list[TraceEntry] = []
    errors: list[dict[str, Any]] = []


class HealthResponse(BaseModel):
    status: str
    demo_mode: bool
    medgemma_backend: str
    active_agent_model: str | None = None
    active_synthesis_model: str | None = None
    knowledge_base_documents: int | None = None
