from __future__ import annotations

from typing import Any

from app.agents.base import BaseAgent
from app.agents.radiology.preprocessing import ImageValidationError, preprocess, validate_image
from app.agents.radiology.schemas import RadiologyResult
from app.models.medgemma import MedGemmaClient, MedGemmaUnavailableError
from app.schemas.common import AgentResult, ErrorCode, now


class RadiologyAgent(BaseAgent):
    """Processes an (optional) medical image and returns structured findings.

    The real model integration point is `_run_model`; today it calls the
    same MedGemmaClient abstraction (multimodal MedGemma can accept an
    image + instruction prompt). Swap in a dedicated CV model here without
    touching validation, error handling, or the LangGraph node that calls
    this agent.
    """

    name = "radiology"

    def __init__(self, medgemma_client: MedGemmaClient, max_retries: int = 2, retry_backoff_seconds: float = 0.5):
        self._client = medgemma_client
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds

    def _run(self, payload: dict[str, Any]) -> AgentResult:
        started = now()
        patient_data = payload.get("patient_data") or {}
        image_bytes: bytes | None = payload.get("image_bytes")
        content_type: str | None = payload.get("image_content_type")
        modality = patient_data.get("imaging_modality") or "unspecified"

        if not patient_data.get("has_imaging") or image_bytes is None:
            # No imaging ordered for this case — a valid, non-error outcome.
            return AgentResult.ok(
                self.name,
                RadiologyResult(modality=modality, findings=[], impression="No imaging was provided for this case.",
                                 confidence=1.0, image_present=False).model_dump(mode="json"),
                model_used="n/a (no image)",
                started_at=started,
            )

        try:
            validated = validate_image(image_bytes, content_type)
        except ImageValidationError as exc:
            code = ErrorCode.PAYLOAD_TOO_LARGE if "exceeds maximum size" in str(exc) else ErrorCode.UNSUPPORTED_MEDIA_TYPE
            return AgentResult.fail(self.name, code, str(exc), started_at=started)

        _ = preprocess(image_bytes)

        try:
            findings_payload = self._run_model(modality, validated.width, validated.height, patient_data)
        except MedGemmaUnavailableError as exc:
            return AgentResult.fail(self.name, ErrorCode.MODEL_UNAVAILABLE, str(exc), recoverable=True, started_at=started)
        except ValueError as exc:
            return AgentResult.fail(self.name, ErrorCode.MALFORMED_MODEL_OUTPUT, str(exc), started_at=started)

        result = RadiologyResult(
            modality=modality,
            findings=findings_payload.get("findings", []),
            impression=findings_payload.get("impression", "No impression generated."),
            confidence=float(findings_payload.get("confidence", 0.5)),
            image_present=True,
        )
        return AgentResult.ok(self.name, result.model_dump(mode="json"), model_used=self._client.name, started_at=started)

    def _run_model(self, modality: str, width: int | None, height: int | None,
                    patient_data: dict[str, Any]) -> dict[str, Any]:
        """In demo mode, produces a conservative, generic structured output
        that clearly flags itself as non-diagnostic. Real deployments should
        replace this with an actual multimodal MedGemma / CV model call that
        receives the pixel data, not just metadata.
        """
        prompt = (
            "# TASK: radiology\n"
            "You are a radiology decision-support assistant. Given only image metadata "
            "(no pixel access in demo mode), return a conservative structured placeholder. "
            'Return JSON: {"findings": [str], "impression": str, "confidence": float}\n'
            f"modality: {modality}, width: {width}, height: {height}, "
            f"symptoms: {patient_data.get('symptoms')}"
        )
        raw = self._client.generate(prompt)
        import json
        import re

        match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        # Deterministic fallback used by the demo backend, which doesn't
        # register a "radiology" task handler (see models/medgemma.py) —
        # this keeps the agent fully functional out of the box.
        return {
            "findings": [f"Image received ({modality}, {width}x{height}px). "
                         "Pixel-level analysis requires a configured multimodal/CV backend."],
            "impression": "Radiology review pending qualified model configuration; treat as non-diagnostic placeholder.",
            "confidence": 0.3,
        }
