from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from app.agents.base import BaseAgent
from app.agents.clinical_reasoning.prompts import build_reasoning_prompt
from app.agents.clinical_reasoning.schemas import ClinicalReasoningResult
from app.clinical_verification.evaluator import run_clinical_pathway_evaluation
from app.models.medgemma import MedGemmaClient, MedGemmaUnavailableError
from app.schemas.common import AgentResult, ErrorCode, now


class ClinicalReasoningAgent(BaseAgent):
    name = "clinical_reasoning"

    def __init__(self, medgemma_client: MedGemmaClient, max_retries: int = 2, retry_backoff_seconds: float = 0.5):
        self._client = medgemma_client
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds

    def _run(self, payload: dict[str, Any]) -> AgentResult:
        started = now()
        patient_data = payload.get("patient_data") or {}
        triage_result = payload.get("triage_result")
        lab_result = payload.get("lab_result")
        radiology_result = payload.get("radiology_result")

        if triage_result is None and lab_result is None and radiology_result is None:
            return AgentResult.fail(
                self.name, ErrorCode.EMPTY_INPUT,
                "At least one of triage/lab/radiology results is required for clinical reasoning.",
                started_at=started,
            )

        # 1. Deterministic clinical evaluation (scores, discordance, pathway-conditional missing data)
        eval_result = run_clinical_pathway_evaluation(
            patient_data, triage_result, lab_result, radiology_result
        )

        prompt = build_reasoning_prompt(
            patient_data, triage_result, lab_result, radiology_result, eval_result
        )
        try:
            raw = self._client.generate_json(prompt, max_tokens=1200)
        except MedGemmaUnavailableError as exc:
            return AgentResult.fail(self.name, ErrorCode.MODEL_UNAVAILABLE, str(exc), recoverable=True, started_at=started)
        except ValueError as exc:
            return AgentResult.fail(self.name, ErrorCode.MALFORMED_MODEL_OUTPUT, str(exc), started_at=started)

        try:
            result = ClinicalReasoningResult.model_validate(raw)
        except ValidationError as exc:
            return AgentResult.fail(
                self.name, ErrorCode.VALIDATION_ERROR,
                f"Clinical reasoning output failed schema validation: {exc.errors()}",
                started_at=started,
            )

        output_data = result.model_dump(mode="json")
        # Attach deterministic clinical evaluation to output data
        output_data["deterministic_scores"] = eval_result["deterministic_scores"]
        output_data["age_boundary_check"] = eval_result["age_boundary_check"]
        output_data["discordance_analysis"] = eval_result["discordance_analysis"]
        output_data["missing_pathway_data"] = eval_result["missing_pathway_data"]
        output_data["suspected_pathways"] = eval_result["suspected_pathways"]

        partial = any(r is None for r in (triage_result, lab_result, radiology_result))
        return AgentResult.ok(
            self.name, output_data, model_used=self._client.name, started_at=started, partial=partial
        )
