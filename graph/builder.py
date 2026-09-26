"""
LangGraph Coordinator / Supervisor.

Graph shape (matches report section 9/11):

    START
      |
      v
    triage_node
      |  (fan-out, unconditional)
      +-----------------------+
      v                       v
    lab_gate               radiology_gate
      | (conditional)         | (conditional)
      v                       v
  lab_node/skip_lab_node   radiology_node/skip_radiology_node
      |                       |
      +-----------+-----------+
                  v
          clinical_reasoning_node
                  |
                  v
              rag_gate (conditional)
                  |
          +-------+-------+
          v               v
       rag_node       skip_rag_node
          |               |
          +-------+-------+
                  v
           aggregate_node
                  |
                  v
                 END

`lab_gate` / `radiology_gate` / `rag_gate` are pass-through nodes that exist
only to host a conditional edge (LangGraph attaches conditional routing to a
node, not to a bare fan-out). They perform no state changes themselves.
"""

from __future__ import annotations

from langgraph.graph import END, StateGraph

from graph.nodes import AgentBundle, make_nodes
from graph.routing import route_lab, route_radiology, route_rag
from state.schema import HospitalState


def _passthrough(state: HospitalState) -> dict:
    return {}


def build_graph(agents: AgentBundle):
    nodes = make_nodes(agents)

    graph = StateGraph(HospitalState)

    graph.add_node("triage_node", nodes["triage_node"])
    graph.add_node("lab_gate", _passthrough)
    graph.add_node("radiology_gate", _passthrough)
    graph.add_node("lab_node", nodes["lab_node"])
    graph.add_node("skip_lab_node", nodes["skip_lab_node"])
    graph.add_node("radiology_node", nodes["radiology_node"])
    graph.add_node("skip_radiology_node", nodes["skip_radiology_node"])
    graph.add_node("clinical_reasoning_node", nodes["clinical_reasoning_node"])
    graph.add_node("rag_gate", _passthrough)
    graph.add_node("rag_node", nodes["rag_node"])
    graph.add_node("skip_rag_node", nodes["skip_rag_node"])
    graph.add_node("aggregate_node", nodes["aggregate_node"])

    graph.set_entry_point("triage_node")

    # Fan-out: Lab and Radiology are independent, evaluated in parallel.
    graph.add_edge("triage_node", "lab_gate")
    graph.add_edge("triage_node", "radiology_gate")

    graph.add_conditional_edges(
        "lab_gate", route_lab, {"lab_node": "lab_node", "skip_lab": "skip_lab_node"}
    )
    graph.add_conditional_edges(
        "radiology_gate",
        route_radiology,
        {"radiology_node": "radiology_node", "skip_radiology": "skip_radiology_node"},
    )

    # Fan-in: Clinical Reasoning waits for both branches.
    graph.add_edge("lab_node", "clinical_reasoning_node")
    graph.add_edge("skip_lab_node", "clinical_reasoning_node")
    graph.add_edge("radiology_node", "clinical_reasoning_node")
    graph.add_edge("skip_radiology_node", "clinical_reasoning_node")

    graph.add_edge("clinical_reasoning_node", "rag_gate")
    graph.add_conditional_edges(
        "rag_gate", route_rag, {"rag_node": "rag_node", "skip_rag": "skip_rag_node"}
    )

    graph.add_edge("rag_node", "aggregate_node")
    graph.add_edge("skip_rag_node", "aggregate_node")

    graph.add_edge("aggregate_node", END)

    return graph.compile()
