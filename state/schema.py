"""
Shared State for the LangGraph workflow.

This is the single object passed between every node in the graph. It is a
TypedDict (LangGraph's native state shape) rather than a Pydantic model,
because LangGraph needs to apply per-key "reducers" to merge concurrent
writes from parallel branches (Lab and Radiology run in parallel -- report
section 9: "التزامن (Orchestration): تشغيل بعض الوكالء بالتوازي").

Field-by-field purpose
----------------------
patient               : the incoming PatientData (read-only after entry).
triage_result         : output of the Triage Agent, or None if not yet run.
lab_result            : output of the Laboratory Agent, or None if skipped
                        (no lab data) / not yet run.
radiology_result      : output of the Radiology Agent, or None if skipped
                        (no image) / not yet run.
clinical_reasoning    : output of the Clinical Reasoning Agent.
rag_result            : output of the Medical RAG Agent, or None if the
                        Clinical Reasoning Agent decided RAG support wasn't
                        needed.
conflicts             : human-readable descriptions of any contradiction the
                        Coordinator noticed between Agent outputs (report:
                        conflicts are surfaced explicitly, never hidden).
final_summary         : the assembled Physician Case Summary. Only present
                        once the workflow reaches the aggregation node.
workflow_status       : coarse status string: "running" | "completed" |
                        "failed". Used by callers (e.g. a future FastAPI
                        endpoint) to know if it's safe to read final_summary.
errors                : list of WorkflowError -- accumulates across the run,
                        never overwritten (uses an "append" reducer so
                        parallel branches don't clobber each other).
execution_trace       : list of TraceEntry -- same append-only behavior,
                        this is what feeds the (future) Agent Workflow
                        Visualization screen.
"""

from __future__ import annotations

import operator
from typing import Annotated, Optional, TypedDict

from schemas.agent_io import (
    ClinicalReasoningOutput,
    FinalSummary,
    LabOutput,
    RAGOutput,
    RadiologyOutput,
    TriageOutput,
)
from schemas.patient import PatientData
from schemas.trace import TraceEntry, WorkflowError


def _append(left: list, right: list) -> list:
    """Reducer: concatenate lists written by parallel branches instead of
    one branch's write overwriting the other's."""
    return (left or []) + (right or [])


class HospitalState(TypedDict, total=False):
    patient: PatientData

    triage_result: Optional[TriageOutput]
    lab_result: Optional[LabOutput]
    radiology_result: Optional[RadiologyOutput]
    clinical_reasoning: Optional[ClinicalReasoningOutput]
    rag_result: Optional[RAGOutput]
    final_summary: Optional[FinalSummary]

    conflicts: Annotated[list[str], _append]
    workflow_status: str

    errors: Annotated[list[WorkflowError], _append]
    execution_trace: Annotated[list[TraceEntry], _append]


def initial_state(patient: PatientData) -> HospitalState:
    """Build the starting state for a fresh workflow run."""
    return HospitalState(
        patient=patient,
        triage_result=None,
        lab_result=None,
        radiology_result=None,
        clinical_reasoning=None,
        rag_result=None,
        final_summary=None,
        conflicts=[],
        workflow_status="running",
        errors=[],
        execution_trace=[],
    )
