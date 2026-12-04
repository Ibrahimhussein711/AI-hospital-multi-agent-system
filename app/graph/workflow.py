"""The LangGraph workflow (docs/architecture.md #2, #9-11).

Triage, Lab, and Radiology run as parallel branches fanning out from a
single entry node (they depend only on the original patient input), then
fan back in to Clinical Reasoning, which requires all three. From there the
flow is strictly sequential: Clinical Reasoning -> Medical RAG -> Final
Agent -> END.

LangGraph is used purely for orchestration/state/routing here — no agent
contains any LangGraph-specific code (docs/architecture.md #27, "Important
Architecture Rule"): each node function is a thin adapter that unpacks
`ClinicalState`, calls a plain-Python agent's `.run(...)`, and writes the
serialized `AgentResult` back into state.
"""

from __future__ import annotations

from typing import Any, Callable

from langgraph.graph import END, START, StateGraph

from app.agents.base import BaseAgent
from app.agents.clinical_reasoning.agent import ClinicalReasoningAgent
from app.agents.final.agent import FinalAgent
from app.agents.lab.agent import LabAgent
from app.agents.medical_rag.agent import MedicalRagAgent
from app.agents.radiology.agent import RadiologyAgent
from app.agents.triage.agent import TriageAgent
from app.config import Settings, get_settings
from app.logging_config import get_logger
from app.models.groq_client import build_qwen_client
from app.models.medgemma import build_medgemma_client, build_radiology_vision_client
from app.rag.retriever import MedicalRetriever
from app.schemas.clinical_state import ClinicalState

logger = get_logger(__name__)


def _trace_entry(node: str, result: dict[str, Any]) -> dict[str, Any]:
    return {
        "node": node,
        "status": result.get("status"),
        "duration_ms": result.get("duration_ms"),
        "model_used": result.get("model_used"),
    }


def _make_node(agent: BaseAgent, state_key: str, input_keys: list[str]) -> Callable[[ClinicalState], dict[str, Any]]:
    """Builds a LangGraph node function for a single-result agent."""

    def node(state: ClinicalState) -> dict[str, Any]:
        payload = {key: state.get(key) for key in input_keys}
        if state.get("_image_bytes") is not None:
            payload["image_bytes"] = state.get("_image_bytes")
            payload["image_content_type"] = state.get("_image_content_type")
        result = agent.run(payload)
        result_dict = result.model_dump(mode="json")
        update: dict[str, Any] = {
            state_key: result_dict,
            "trace": [_trace_entry(agent.name, result_dict)],
        }
        if result_dict["status"] == "error":
            update["errors"] = [{"node": agent.name, **result_dict["errors"][0]}]
        return update

    return node


class ClinicalWorkflow:
    """Builds and runs the compiled LangGraph app."""

    def __init__(self, settings: Settings | None = None):
        self._settings = settings or get_settings()
        medgemma = build_medgemma_client(self._settings)
        radiology_vision = build_radiology_vision_client(self._settings)
        qwen = build_qwen_client(self._settings)
        retriever = MedicalRetriever(self._settings)

        retries = self._settings.agent_max_retries
        backoff = self._settings.agent_retry_backoff_seconds

        self.triage_agent = TriageAgent(medgemma, retries, backoff)
        self.lab_agent = LabAgent(medgemma, retries, backoff)
        self.radiology_agent = RadiologyAgent(medgemma, retries, backoff, vision_client=radiology_vision)
        self.reasoning_agent = ClinicalReasoningAgent(medgemma, retries, backoff)
        self.rag_agent = MedicalRagAgent(retriever, qwen, retries, backoff)
        self.final_agent = FinalAgent(qwen, retries, backoff)

        self._graph = self._build_graph()

    def _build_graph(self):
        graph = StateGraph(ClinicalState)

        graph.add_node("triage", _make_node(self.triage_agent, "triage_result", ["patient_data"]))
        graph.add_node("lab", _make_node(self.lab_agent, "lab_result", ["patient_data"]))
        graph.add_node("radiology", _make_node(self.radiology_agent, "radiology_result", ["patient_data"]))
        graph.add_node("reasoning", self._reasoning_node)
        graph.add_node("medical_rag", self._medical_rag_node)
        graph.add_node("final", self._final_node)

        graph.add_edge(START, "triage")
        graph.add_edge(START, "lab")
        graph.add_edge(START, "radiology")
        graph.add_edge("triage", "reasoning")
        graph.add_edge("lab", "reasoning")
        graph.add_edge("radiology", "reasoning")
        graph.add_edge("reasoning", "medical_rag")
        graph.add_edge("medical_rag", "final")
        graph.add_edge("final", END)

        return graph.compile()

    def _reasoning_node(self, state: ClinicalState) -> dict[str, Any]:
        payload = {
            "patient_data": state.get("patient_data"),
            "triage_result": state.get("triage_result"),
            "lab_result": state.get("lab_result"),
            "radiology_result": state.get("radiology_result"),
        }
        result = self.reasoning_agent.run(payload)
        result_dict = result.model_dump(mode="json")
        data = result_dict.get("data") or {}

        update: dict[str, Any] = {
            "clinical_reasoning": result_dict,
            "deterministic_scores": data.get("deterministic_scores"),
            "discordance_analysis": data.get("discordance_analysis"),
            "missing_pathway_data": data.get("missing_pathway_data"),
            "trace": [_trace_entry(self.reasoning_agent.name, result_dict)],
        }
        if result_dict["status"] == "error":
            update["errors"] = [{"node": self.reasoning_agent.name, **result_dict["errors"][0]}]
        return update

    def _medical_rag_node(self, state: ClinicalState) -> dict[str, Any]:
        # Unpack the clinical_reasoning data dictionary for the query
        reasoning_data = (state.get("clinical_reasoning") or {}).get("data") or {}
        payload = {"patient_data": state.get("patient_data"), "clinical_reasoning": reasoning_data}
        result = self.rag_agent.run(payload)
        result_dict = result.model_dump(mode="json")
        documents = (result_dict.get("data") or {}).get("documents", [])
        update: dict[str, Any] = {
            "rag_result": result_dict,
            "rag_context": documents,
            "evidence_citations": documents,
            "trace": [_trace_entry(self.rag_agent.name, result_dict)],
        }
        if result_dict["status"] == "error":
            update["errors"] = [{"node": self.rag_agent.name, **result_dict["errors"][0]}]
        return update

    def _final_node(self, state: ClinicalState) -> dict[str, Any]:
        reasoning_data = (state.get("clinical_reasoning") or {}).get("data") or {}
        payload = {
            "patient_data": state.get("patient_data"),
            "clinical_reasoning": reasoning_data,
            "rag_context": state.get("rag_context"),
        }
        result = self.final_agent.run(payload)
        result_dict = result.model_dump(mode="json")
        final_data = result_dict.get("data") or {}

        update: dict[str, Any] = {
            "final_response": result_dict,
            "sbar_handoff": final_data.get("sbar_handoff"),
            "trace": [_trace_entry(self.final_agent.name, result_dict)],
        }
        if result_dict["status"] == "error":
            update["errors"] = [{"node": self.final_agent.name, **result_dict["errors"][0]}]
        return update

    def run(self, state: ClinicalState) -> ClinicalState:
        logger.info("Starting clinical workflow for case_id=%s", state.get("case_id"))
        final_state = self._graph.invoke(state)
        logger.info("Completed clinical workflow for case_id=%s", state.get("case_id"))
        return final_state

    def stream(self, state: ClinicalState):
        yield from self._graph.stream(state, stream_mode="updates")
