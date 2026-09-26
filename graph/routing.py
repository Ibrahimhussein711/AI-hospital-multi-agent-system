"""
Conditional routing functions.

Report section 9/10: the Coordinator does NOT run a rigid fixed pipeline --
it decides, based on which data is actually available, whether to call Lab,
Radiology, and (after Clinical Reasoning) whether RAG support is needed.

These functions are pure: given the current HospitalState, return the name
of the next node. They never mutate state (LangGraph conditional-edge
functions aren't supposed to) -- the *_gate nodes and the skip_* nodes are
what actually record what happened, in graph/nodes.py.
"""

from __future__ import annotations

from state.schema import HospitalState


def route_lab(state: HospitalState) -> str:
    patient = state["patient"]
    if patient.lab_data is not None and patient.lab_data.tests:
        return "lab_node"
    return "skip_lab"


def route_radiology(state: HospitalState) -> str:
    patient = state["patient"]
    if patient.imaging_data is not None:
        return "radiology_node"
    return "skip_radiology"


def route_rag(state: HospitalState) -> str:
    reasoning = state.get("clinical_reasoning")
    if reasoning is not None and reasoning.requires_rag_support:
        return "rag_node"
    return "skip_rag"
