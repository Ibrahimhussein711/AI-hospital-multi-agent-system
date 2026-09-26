"""
Agent Interface.

Every Agent (mock or real) implements this tiny Protocol: a single `run`
method taking that Agent's `*Input` model and returning its `*Output` model.

This is the seam described in the report and requested by Ibrahim: swapping
`MockTriageAgent` for `RealTriageAgent` means writing a class that satisfies
this Protocol -- nothing in graph/ has to change, because graph/nodes.py only
ever calls `agent.run(input_model)` through this interface (dependency
injection: the graph is built with whichever agent instances are passed in,
see graph/builder.py).

`AgentError` is the one exception type Agents are expected to raise on
failure; the Coordinator (graph/nodes.py) catches this specifically and
records it. Any other exception is still caught (Step 9: "unexpected
failures") but treated as a bug to surface loudly in the trace.
"""

from __future__ import annotations

from typing import Protocol, TypeVar

InputT = TypeVar("InputT", contravariant=True)
OutputT = TypeVar("OutputT", covariant=True)


class AgentError(Exception):
    """Raised by an Agent implementation to signal an expected failure
    (e.g. upstream service down, model timeout). The Coordinator records
    this in state['errors'] and the trace, then follows its error policy."""


class Agent(Protocol[InputT, OutputT]):
    def run(self, data: InputT) -> OutputT:
        ...
