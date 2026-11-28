from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from app.agents.base import BaseAgent
from app.agents.triage.prompts import build_triage_prompt
from app.agents.triage.schemas import TriageResult
from app.models.medgemma import MedGemmaClient, MedGemmaUnavailableError
from app.schemas.common import AgentResult, ErrorCode, now


class TriageAgent(BaseAgent):
    name = "triage"

    def __init__(self, medgemma_client: MedGemmaClient, max_retries: int = 2, retry_backoff_seconds: float = 0.5):
        self._client = medgemma_client
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds

    def _run(self, payload: dict[str, Any]) -> AgentResult:
        started = now()
        patient_data = payload.get("patient_data")

        if patient_data is None:
            return AgentResult.fail(self.name, ErrorCode.EMPTY_INPUT, "patient_data is required.", started_at=started)
        if not patient_data.get("symptoms") and not patient_data.get("free_text_notes"):
            return AgentResult.fail(
                self.name, ErrorCode.EMPTY_INPUT,
                "At least one symptom or free-text note is required for triage.",
                started_at=started,
            )

        prompt = build_triage_prompt(patient_data)
        try:
            raw = self._client.generate_json(prompt)
        except MedGemmaUnavailableError as exc:
            return AgentResult.fail(self.name, ErrorCode.MODEL_UNAVAILABLE, str(exc), recoverable=True, started_at=started)
        except ValueError as exc:
            return AgentResult.fail(self.name, ErrorCode.MALFORMED_MODEL_OUTPUT, str(exc), started_at=started)

        try:
            result = TriageResult.model_validate(raw)
        except ValidationError as exc:
            return AgentResult.fail(
                self.name, ErrorCode.VALIDATION_ERROR,
                f"Triage output failed schema validation: {exc.errors()}",
                started_at=started,
            )

        return AgentResult.ok(self.name, result.model_dump(mode="json"), model_used=self._client.name, started_at=started)
