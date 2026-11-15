"""
Service boundary.

Entry point for running patient workflows through the LangGraph Coordinator:

    from services.workflow_service import run_patient_workflow, default_real_bundle
    final_state = run_patient_workflow(patient_data, agents=default_real_bundle())

Supports both `default_mock_bundle()` (offline, fast mock unit testing) and
`default_real_bundle()` (full MedGemma, deterministic lab calculator, image
validation, Qdrant RAG, and Groq/Qwen synthesis).
"""

from __future__ import annotations

from typing import Iterator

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
    """All-Mock bundle -- for unit tests and offline testing."""
    return AgentBundle(
        triage=MockTriageAgent(),
        lab=MockLabAgent(),
        radiology=MockRadiologyAgent(),
        clinical_reasoning=MockClinicalReasoningAgent(),
        rag=MockRAGAgent(),
        final_summary=MockFinalSummaryAgent(),
    )


def default_real_bundle(settings=None) -> AgentBundle:
    """Real Agents bundle backed by MedGemma, Qdrant, and Groq/Qwen (with demo fallbacks)."""
    from agents.clinical_reasoning_agent import RealClinicalReasoningAgent
    from agents.final_summary_agent import RealFinalSummaryAgent
    from agents.lab_agent import RealLabAgent
    from agents.radiology_agent import RealRadiologyAgent
    from agents.rag_agent import RealRAGAgent
    from agents.triage_agent import RealTriageAgent

    return AgentBundle(
        triage=RealTriageAgent(settings),
        lab=RealLabAgent(settings),
        radiology=RealRadiologyAgent(settings),
        clinical_reasoning=RealClinicalReasoningAgent(settings),
        rag=RealRAGAgent(settings),
        final_summary=RealFinalSummaryAgent(settings),
    )


def run_patient_workflow(
    patient_data: PatientData, agents: AgentBundle | None = None
) -> HospitalState:
    """Run one patient case through the full Coordinator graph and return the
    final HospitalState (see state/schema.py)."""
    agents = agents or default_mock_bundle()
    compiled_graph = build_graph(agents)
    result = compiled_graph.invoke(initial_state(patient_data))
    return result


def stream_patient_workflow(
    patient_data: PatientData, agents: AgentBundle | None = None
) -> Iterator[dict]:
    """Yields state updates step-by-step as each LangGraph node finishes."""
    agents = agents or default_real_bundle()
    compiled_graph = build_graph(agents)
    yield from compiled_graph.stream(initial_state(patient_data), stream_mode="updates")
