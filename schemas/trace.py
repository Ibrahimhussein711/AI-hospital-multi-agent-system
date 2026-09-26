"""
Execution trace schema.

Report section 17 ("Agent Workflow Visualization") says the Dashboard should
be able to show, for a given case: which Agent ran, in what order, what its
inputs/outputs were, and how long it took -- built on top of the state trace
LangGraph keeps automatically.

Ibrahim's scope is to EXPOSE this trace data from the orchestration layer.
The actual Dashboard rendering is explicitly out of scope (frontend is not
part of the Orchestration & Integration responsibility).
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class AgentStatus(str, Enum):
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    INVALID_OUTPUT = "invalid_output"


class TraceEntry(BaseModel):
    """One row of the execution trace -- one Agent invocation (or skip)."""

    agent_name: str
    status: AgentStatus
    started_at: datetime
    finished_at: Optional[datetime] = None
    duration_ms: Optional[float] = None
    input_summary: str = ""
    output_summary: str = ""
    error: Optional[str] = None

    def mark_finished(
        self,
        status: AgentStatus,
        output_summary: str = "",
        error: Optional[str] = None,
    ) -> "TraceEntry":
        self.finished_at = datetime.now(timezone.utc)
        self.status = status
        self.output_summary = output_summary
        self.error = error
        if self.started_at and self.finished_at:
            self.duration_ms = (
                self.finished_at - self.started_at
            ).total_seconds() * 1000
        return self


class WorkflowError(BaseModel):
    """A recorded error. Errors are NEVER silently swallowed (report + user
    Step 9): every failure must show up here AND in the trace."""

    agent_name: str
    message: str
    occurred_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    recoverable: bool = True
