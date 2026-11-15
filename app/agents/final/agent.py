from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from app.agents.base import BaseAgent
from app.agents.final.prompts import FINAL_SYSTEM_PROMPT, build_final_prompt
from app.agents.final.schemas import FinalSummary
from app.models.groq_client import QwenClient, QwenUnavailableError
from app.schemas.common import AgentResult, ErrorCode, now
from app.utils.json_extract import extract_json


class FinalAgent(BaseAgent):
    name = "final"

    def __init__(self, qwen_client: QwenClient, max_retries: int = 2, retry_backoff_seconds: float = 0.5):
        self._client = qwen_client
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds

    def _run(self, payload: dict[str, Any]) -> AgentResult:
        started = now()
        clinical_reasoning = payload.get("clinical_reasoning")
        if not clinical_reasoning:
            return AgentResult.fail(
                self.name, ErrorCode.EMPTY_INPUT, "clinical_reasoning is required for the final summary.",
                started_at=started,
            )

        rag_context = payload.get("rag_context") or []
        patient_data = payload.get("patient_data") or {}
        user_prompt = build_final_prompt(patient_data, clinical_reasoning, rag_context)

        try:
            raw_text = self._client.generate(FINAL_SYSTEM_PROMPT, user_prompt, max_tokens=800)
            raw = extract_json(raw_text)
        except QwenUnavailableError as exc:
            return AgentResult.fail(self.name, ErrorCode.MODEL_UNAVAILABLE, str(exc), recoverable=True, started_at=started)
        except ValueError as exc:
            return AgentResult.fail(self.name, ErrorCode.MALFORMED_MODEL_OUTPUT, str(exc), started_at=started)

        try:
            result = FinalSummary.model_validate(raw)
        except ValidationError as exc:
            return AgentResult.fail(
                self.name, ErrorCode.VALIDATION_ERROR,
                f"Final summary failed schema validation: {exc.errors()}",
                started_at=started,
            )

        return AgentResult.ok(self.name, result.model_dump(mode="json"), model_used=self._client.name, started_at=started)
