"""
BaseAgent: the common retry/error-handling skeleton every specialized agent
inherits, so that Triage/Lab/Radiology/Reasoning/RAG/Final all fail the same
predictable way (docs/architecture.md #10, #11).
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any

from app.logging_config import get_logger
from app.schemas.common import AgentResult, AgentStatus, ErrorCode, now

logger = get_logger(__name__)


class BaseAgent(ABC):
    name: str = "base_agent"
    max_retries: int = 2
    retry_backoff_seconds: float = 0.5

    @abstractmethod
    def _run(self, payload: dict[str, Any]) -> AgentResult:
        """Subclasses implement the actual logic and must not raise for
        expected failure modes — only for truly unexpected bugs, which
        `run()` still catches and converts into an INTERNAL_ERROR result."""

    def run(self, payload: dict[str, Any]) -> AgentResult:
        started = now()
        logger.info("%s started", self.name)

        last_result: AgentResult | None = None
        for attempt in range(1, self.max_retries + 2):
            try:
                result = self._run(payload)
            except Exception as exc:  # noqa: BLE001 - last line of defense
                logger.exception("%s raised an unhandled exception on attempt %s", self.name, attempt)
                result = AgentResult.fail(
                    agent=self.name,
                    code=ErrorCode.INTERNAL_ERROR,
                    message=str(exc),
                    recoverable=True,
                    started_at=started,
                )

            last_result = result
            recoverable_error = (
                result.status == AgentStatus.ERROR
                and result.errors
                and result.errors[0].recoverable
            )
            if not recoverable_error:
                break

            if attempt <= self.max_retries:
                logger.warning(
                    "%s recoverable failure on attempt %s/%s: %s — retrying",
                    self.name, attempt, self.max_retries + 1,
                    result.errors[0].message if result.errors else "unknown",
                )
                time.sleep(self.retry_backoff_seconds * attempt)

        assert last_result is not None
        last_result.duration_ms = round((time.perf_counter() - started) * 1000, 2)
        logger.info("%s finished with status=%s in %.1fms", self.name, last_result.status, last_result.duration_ms or 0)
        return last_result
