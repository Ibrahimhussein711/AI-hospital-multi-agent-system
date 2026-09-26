"""
Service boundary.

Step 16 of the request: don't build FastAPI yet, but prepare a clean entry
point that a future `POST /patients/{id}/run-workflow` endpoint can call
directly:

    from services.workflow_service import run_patient_workflow
    final_state = run_patient_workflow(patient_data)

`run_patient_workflow` defaults to an all-Mock AgentBundle so it works today
with zero real Agents. Pass `agents=` explicitly (tests do this) to use a
different bundle -- e.g. one Mock configured to fail, for error-handling
tests, or eventually a mix of real + mock agents during incremental
integration.
"""

from __future__ import annotations

from graph.builder import build_graph
from graph.nodes import AgentBundle
from mocks.mock_clinical import MockClinicalReasoningAgent
from mocks.mock_final_summary import MockFinalSummaryAgent
from mocks.mock_lab import MockLabAgent
from mocks.mock_radiology import MockRadiologyAgent
from mocks.mock_rag import MockRAGAgent
from mocks.mock_triage import MockTriageAgent
from schemas.patient import PatientData
from state.schema import HospitalState, initial_state


def default_mock_bundle() -> AgentBundle:
    """All-Mock bundle -- what `demo.py` and most tests use."""
    return AgentBundle(
        triage=MockTriageAgent(),
        lab=MockLabAgent(),
        radiology=MockRadiologyAgent(),
        clinical_reasoning=MockClinicalReasoningAgent(),
        rag=MockRAGAgent(),
        final_summary=MockFinalSummaryAgent(),
    )


def run_patient_workflow(
    patient_data: PatientData, agents: AgentBundle | None = None
) -> HospitalState:
    """Run one patient case through the full Coordinator graph and return the
    final HospitalState (a dict-like object -- see state/schema.py)."""
    agents = agents or default_mock_bundle()
    compiled_graph = build_graph(agents)
    result = compiled_graph.invoke(initial_state(patient_data))
    return result
