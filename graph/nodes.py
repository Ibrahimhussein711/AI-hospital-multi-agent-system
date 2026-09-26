"""
Node implementations.

Every real node follows the same shape:
    1. Start a TraceEntry.
    2. Build that Agent's `*Input` model from the shared state.
    3. Call `agent.run(input_model)` inside a try/except.
    4. Validate the returned value against the Agent's `*Output` schema.
    5. Return a partial state update: the result (or None), plus the
       trace entry and any WorkflowError, appended.

This is the ONE place that knows how to talk to an Agent through the
`Agent` protocol (agents/base.py) -- swapping a Mock for a Real agent never
touches this file, only `services/workflow_service.py` (or wherever agents
are instantiated) changes.

`AgentBundle` is simple dependency injection: the graph is built once per
set of agent instances, which is what makes "replace Mock with Real" a
one-line change (see docs/AGENT_INTEGRATION.md).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional, Type

from pydantic import BaseModel, ValidationError

from agents.base import Agent, AgentError
from schemas.agent_io import (
    ClinicalReasoningInput,
    ClinicalReasoningOutput,
    FinalSummary,
    FinalSummaryInput,
    LabInput,
    LabOutput,
    RAGInput,
    RAGOutput,
    RadiologyInput,
    RadiologyOutput,
    TriageInput,
    TriageOutput,
)
from schemas.trace import AgentStatus, TraceEntry, WorkflowError
from state.schema import HospitalState


@dataclass
class AgentBundle:
    """Holds one instance of every Agent used by the graph. Swap any field
    for a real implementation (as long as it satisfies the `Agent`
    Protocol) without touching graph/builder.py or graph/nodes.py."""

    triage: Agent
    lab: Agent
    radiology: Agent
    clinical_reasoning: Agent
    rag: Agent
    final_summary: Agent


def _invoke(
    agent: Agent,
    input_model: BaseModel,
    output_cls: Type[BaseModel],
    agent_name: str,
) -> tuple[Optional[BaseModel], TraceEntry, Optional[WorkflowError]]:
    """Shared invoke-validate-trace logic used by every real node."""
    trace = TraceEntry(
        agent_name=agent_name,
        status=AgentStatus.SUCCESS,  # optimistic; corrected below on failure
        started_at=datetime.now(timezone.utc),
        input_summary=_summarize(input_model),
    )

    try:
        raw_result = agent.run(input_model)
    except AgentError as exc:
        trace.mark_finished(AgentStatus.FAILED, error=str(exc))
        return None, trace, WorkflowError(agent_name=agent_name, message=str(exc))
    except Exception as exc:  # noqa: BLE001 - Step 9: "unexpected failures"
        trace.mark_finished(AgentStatus.FAILED, error=f"Unexpected error: {exc!r}")
        return None, trace, WorkflowError(
            agent_name=agent_name, message=f"Unexpected error: {exc!r}", recoverable=False
        )

    # Schema validation: an Agent must return either an instance of the
    # expected output class, or something that can be validated into one.
    try:
        if isinstance(raw_result, output_cls):
            result = raw_result
        else:
            result = output_cls.model_validate(raw_result)
    except ValidationError as exc:
        trace.mark_finished(AgentStatus.INVALID_OUTPUT, error=str(exc))
        return None, trace, WorkflowError(
            agent_name=agent_name,
            message=f"Invalid output schema: {exc}",
        )

    trace.mark_finished(AgentStatus.SUCCESS, output_summary=_summarize(result))
    return result, trace, None


def _summarize(model: BaseModel, max_len: int = 200) -> str:
    text = model.model_dump_json()
    return text if len(text) <= max_len else text[: max_len - 3] + "..."


def _skip_trace(agent_name: str, reason: str) -> TraceEntry:
    now = datetime.now(timezone.utc)
    return TraceEntry(
        agent_name=agent_name,
        status=AgentStatus.SKIPPED,
        started_at=now,
        finished_at=now,
        duration_ms=0.0,
        output_summary=reason,
    )


def make_nodes(agents: AgentBundle) -> dict[str, Any]:
    """Build every node function, closing over the given AgentBundle."""

    def triage_node(state: HospitalState) -> dict:
        patient = state["patient"]
        vitals = patient.vital_signs.model_dump() if patient.vital_signs else None
        input_model = TriageInput(
            symptoms=patient.symptoms,
            vital_signs=vitals,
            medical_history=patient.medical_history,
        )
        result, trace, error = _invoke(agents.triage, input_model, TriageOutput, "triage")
        update: dict = {"execution_trace": [trace]}
        if result is not None:
            update["triage_result"] = result
        if error is not None:
            update["errors"] = [error]
        return update

    def lab_node(state: HospitalState) -> dict:
        patient = state["patient"]
        input_model = LabInput(tests=patient.lab_data.tests)
        result, trace, error = _invoke(agents.lab, input_model, LabOutput, "laboratory")
        update: dict = {"execution_trace": [trace]}
        if result is not None:
            update["lab_result"] = result
        if error is not None:
            update["errors"] = [error]
        return update

    def skip_lab_node(state: HospitalState) -> dict:
        return {
            "execution_trace": [_skip_trace("laboratory", "Skipped: no lab data available.")],
            "lab_result": None,
        }

    def radiology_node(state: HospitalState) -> dict:
        patient = state["patient"]
        input_model = RadiologyInput(
            image_reference=patient.imaging_data.image_reference,
            modality=patient.imaging_data.modality,
        )
        result, trace, error = _invoke(
            agents.radiology, input_model, RadiologyOutput, "radiology"
        )
        update: dict = {"execution_trace": [trace]}
        if result is not None:
            update["radiology_result"] = result
        if error is not None:
            update["errors"] = [error]
        return update

    def skip_radiology_node(state: HospitalState) -> dict:
        return {
            "execution_trace": [
                _skip_trace("radiology", "Skipped: no imaging data available.")
            ],
            "radiology_result": None,
        }

    def clinical_reasoning_node(state: HospitalState) -> dict:
        triage_result = state.get("triage_result")
        if triage_result is None:
            # Triage is a required predecessor (report: it's the first Agent
            # called, and everything downstream depends on it). If it never
            # produced a result (failed), we cannot safely reason clinically.
            trace = _skip_trace(
                "clinical_reasoning",
                "Skipped: no triage result available (Triage failed or was invalid).",
            )
            return {"execution_trace": [trace]}

        input_model = ClinicalReasoningInput(
            triage=triage_result,
            lab=state.get("lab_result"),
            radiology=state.get("radiology_result"),
        )
        result, trace, error = _invoke(
            agents.clinical_reasoning,
            input_model,
            ClinicalReasoningOutput,
            "clinical_reasoning",
        )
        update: dict = {"execution_trace": [trace]}
        if result is not None:
            update["clinical_reasoning"] = result
        if error is not None:
            update["errors"] = [error]
        return update

    def rag_node(state: HospitalState) -> dict:
        patient = state["patient"]
        reasoning = state.get("clinical_reasoning")
        leading = (
            reasoning.differential_possibilities[0].condition
            if reasoning and reasoning.differential_possibilities
            else ""
        )
        query = f"{patient.symptoms} {leading}".strip()
        input_model = RAGInput(query=query)
        result, trace, error = _invoke(agents.rag, input_model, RAGOutput, "medical_rag")
        update: dict = {"execution_trace": [trace]}
        if result is not None:
            update["rag_result"] = result
        if error is not None:
            update["errors"] = [error]
        return update

    def skip_rag_node(state: HospitalState) -> dict:
        return {
            "execution_trace": [
                _skip_trace("medical_rag", "Skipped: RAG support not required.")
            ],
            "rag_result": None,
        }

    def aggregate_node(state: HospitalState) -> dict:
        input_model = FinalSummaryInput(
            triage=state.get("triage_result"),
            lab=state.get("lab_result"),
            radiology=state.get("radiology_result"),
            clinical_reasoning=state.get("clinical_reasoning"),
            rag=state.get("rag_result"),
            conflicts=state.get("conflicts", []),
        )
        result, trace, error = _invoke(
            agents.final_summary, input_model, FinalSummary, "final_summary"
        )
        update: dict = {"execution_trace": [trace]}
        if result is not None:
            update["final_summary"] = result
            update["workflow_status"] = "completed"
        else:
            update["workflow_status"] = "failed"
        if error is not None:
            update["errors"] = [error]
        return update

    return {
        "triage_node": triage_node,
        "lab_node": lab_node,
        "skip_lab_node": skip_lab_node,
        "radiology_node": radiology_node,
        "skip_radiology_node": skip_radiology_node,
        "clinical_reasoning_node": clinical_reasoning_node,
        "rag_node": rag_node,
        "skip_rag_node": skip_rag_node,
        "aggregate_node": aggregate_node,
    }
