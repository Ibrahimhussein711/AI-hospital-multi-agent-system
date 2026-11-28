"""
The universal agent-result envelope.

Every specialized agent returns an `AgentResult`, regardless of what kind
of structured payload it carries in `data`. LangGraph nodes, the API layer,
and the frontend all key off `status` first, so a caller never has to
guess whether a dict is a "real" result or a half-filled error.
"""

from __future__ import annotations

import time
from enum import Enum
from typing import Any, Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class AgentStatus(str, Enum):
    SUCCESS = "success"
    PARTIAL = "partial"  # produced a result, but with degraded confidence / skipped steps
    ERROR = "error"


class ErrorCode(str, Enum):
    MODEL_UNAVAILABLE = "MODEL_UNAVAILABLE"
    MODEL_TIMEOUT = "MODEL_TIMEOUT"
    INVALID_INPUT = "INVALID_INPUT"
    EMPTY_INPUT = "EMPTY_INPUT"
    MALFORMED_MODEL_OUTPUT = "MALFORMED_MODEL_OUTPUT"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    RETRIEVAL_FAILED = "RETRIEVAL_FAILED"
    UNSUPPORTED_MEDIA_TYPE = "UNSUPPORTED_MEDIA_TYPE"
    PAYLOAD_TOO_LARGE = "PAYLOAD_TOO_LARGE"
    INTERNAL_ERROR = "INTERNAL_ERROR"


class AgentError(BaseModel):
    code: ErrorCode
    message: str
    recoverable: bool = False


class AgentResult(BaseModel, Generic[T]):
    status: AgentStatus
    agent: str
    data: T | None = None
    errors: list[AgentError] = Field(default_factory=list)
    duration_ms: float | None = None
    model_used: str | None = None

    @classmethod
    def ok(cls, agent: str, data: Any, model_used: str | None = None, started_at: float | None = None,
            partial: bool = False) -> "AgentResult":
        return cls(
            status=AgentStatus.PARTIAL if partial else AgentStatus.SUCCESS,
            agent=agent,
            data=data,
            model_used=model_used,
            duration_ms=_elapsed_ms(started_at),
        )

    @classmethod
    def fail(cls, agent: str, code: ErrorCode, message: str, recoverable: bool = False,
              started_at: float | None = None) -> "AgentResult":
        return cls(
            status=AgentStatus.ERROR,
            agent=agent,
            errors=[AgentError(code=code, message=message, recoverable=recoverable)],
            duration_ms=_elapsed_ms(started_at),
        )


def _elapsed_ms(started_at: float | None) -> float | None:
    if started_at is None:
        return None
    return round((time.perf_counter() - started_at) * 1000, 2)


def now() -> float:
    return time.perf_counter()
