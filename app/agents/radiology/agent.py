from __future__ import annotations

import json
from json import JSONDecoder
from typing import Any

from app.agents.base import BaseAgent
from app.agents.radiology.preprocessing import ImageValidationError, preprocess, validate_image
from app.agents.radiology.schemas import RadiologyResult
from app.logging_config import get_logger
from app.models.medgemma import MedGemmaClient, MedGemmaUnavailableError
from app.schemas.common import AgentResult, ErrorCode, now

logger = get_logger(__name__)


def _parse_json_object(raw_response: str) -> dict[str, Any] | None:
    decoder = JSONDecoder()
    for start, character in enumerate(raw_response):
        if character != "{":
            continue
        try:
            value, _ = decoder.raw_decode(raw_response[start:])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    return None


class RadiologyAgent(BaseAgent):
    """Processes an (optional) medical image and returns structured findings.

    Supports multimodal MedGemma (via Ollama or any vision-capable MedGemmaClient)
    by sending the validated image pixel bytes directly, with graceful fallback
    to metadata-only / deterministic output when no vision backend is reachable.
    """

    name = "radiology"

    def __init__(
        self,
        medgemma_client: MedGemmaClient,
        max_retries: int = 2,
        retry_backoff_seconds: float = 0.5,
        vision_client: MedGemmaClient | None = None,
    ):
        self._client = medgemma_client
        self._vision_client = vision_client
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
                RadiologyResult(
                    modality=modality,
                    findings=[],
                    impression="No imaging was provided for this case.",
                    confidence=1.0,
                    image_present=False,
                ).model_dump(mode="json"),
                model_used="n/a (no image)",
                started_at=started,
            )

        try:
            validated = validate_image(image_bytes, content_type)
        except ImageValidationError as exc:
            code = ErrorCode.PAYLOAD_TOO_LARGE if "exceeds maximum size" in str(exc) else ErrorCode.UNSUPPORTED_MEDIA_TYPE
            return AgentResult.fail(self.name, code, str(exc), started_at=started)

        processed_bytes = preprocess(image_bytes)

        try:
            findings_payload, model_used = self._run_model(
                modality,
                validated.width,
                validated.height,
                patient_data,
                processed_bytes,
            )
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
        return AgentResult.ok(self.name, result.model_dump(mode="json"), model_used=model_used, started_at=started)

    def _run_model(
        self,
        modality: str,
        width: int | None,
        height: int | None,
        patient_data: dict[str, Any],
        image_bytes: bytes,
    ) -> tuple[dict[str, Any], str]:
        symptoms = patient_data.get("symptoms") or "not provided"
        vision_prompt = (
            "Review the attached medical image for decision support. Do not claim a "
            "definitive diagnosis; describe visible observations conservatively and "
            "recommend qualified clinician review. Return only a JSON object with "
            'keys "findings" (array of strings), "impression" (string), and '
            '"confidence" (number from 0 to 1).\n'
            f"Imaging modality: {modality}\n"
            f"Clinical context: {symptoms}"
        )

        # 1. Prefer multimodal vision if primary client or dedicated vision_client supports it.
        vision_target = (
            self._client
            if getattr(self._client, "supports_vision", False)
            else self._vision_client
        )
        if vision_target is not None and getattr(vision_target, "supports_vision", False):
            try:
                raw = vision_target.generate_with_image(vision_prompt, image_bytes, max_tokens=300)
                parsed = _parse_json_object(raw)
                if parsed is not None:
                    model_label = getattr(vision_target, "_model", None)
                    used = f"{vision_target.name} ({model_label})" if model_label else vision_target.name
                    return parsed, used
            except (MedGemmaUnavailableError, ValueError) as exc:
                logger.warning(
                    "Multimodal vision client unavailable (%s); falling back to text/metadata client.",
                    exc,
                )

        # 2. Fallback to configured text/demo client with image metadata.
        metadata_prompt = (
            "# TASK: radiology\n"
            "You are a radiology decision-support assistant. Given only image metadata "
            "(no pixel access), return a conservative structured placeholder. "
            'Return JSON: {"findings": [str], "impression": str, "confidence": float}\n'
            f"modality: {modality}, width: {width}, height: {height}, "
            f"symptoms: {symptoms}"
        )
        raw = self._client.generate(metadata_prompt)
        parsed = _parse_json_object(raw)
        if parsed is not None:
            return parsed, self._client.name

        return {
            "findings": [
                f"Image received ({modality}, {width}x{height}px). "
                "Pixel-level analysis requires a configured multimodal/CV backend."
            ],
            "impression": "Radiology review pending qualified model configuration; treat as non-diagnostic placeholder.",
            "confidence": 0.3,
        }, self._client.name
