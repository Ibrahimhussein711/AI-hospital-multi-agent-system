from __future__ import annotations

import json
from json import JSONDecoder
from typing import Any, Callable

from model import generate_response
from preprocessor import validate_image
from schemas import RadiologyResult


class RadiologyAgent:
    """Validate an image, send its pixels to MedGemma, and validate the result."""

    name = "radiology"

    def __init__(self, response_generator: Callable[..., str] = generate_response) -> None:
        self._generate_response = response_generator

    def run(self, payload: dict[str, Any]) -> RadiologyResult:
        patient_data = payload.get("patient_data") or {}
        if not isinstance(patient_data, dict):
            raise ValueError("'patient_data' must be an object.")

        modality = patient_data.get("imaging_modality") or "unspecified"
        if not isinstance(modality, str):
            raise ValueError("'imaging_modality' must be a string.")

        image_bytes = payload.get("image_bytes")
        if image_bytes is None or not patient_data.get("has_imaging", True):
            return RadiologyResult(
                modality=modality,
                findings=[],
                impression="No imaging was provided for this case.",
                confidence=0.0,
                image_present=False,
            )
        if not isinstance(image_bytes, bytes):
            raise ValueError("'image_bytes' must contain image bytes.")

        content_type = payload.get("image_content_type")
        if content_type is not None and not isinstance(content_type, str):
            raise ValueError("'image_content_type' must be a string.")
        validate_image(image_bytes, content_type)

        prompt = self._build_prompt(modality, patient_data.get("symptoms"))
        raw_response = self._generate_response(prompt, image_bytes=image_bytes)
        result_data = self._parse_result(raw_response)
        result_data["modality"] = modality
        result_data["image_present"] = True
        return RadiologyResult.model_validate(result_data)

    @staticmethod
    def _build_prompt(modality: str, symptoms: Any) -> str:
        return (
            "Review the attached medical image for decision support. Do not claim a "
            "definitive diagnosis; describe visible observations conservatively and "
            "recommend qualified clinician review. Return only a JSON object with "
            'keys "findings" (array of strings), "impression" (string), and '
            '"confidence" (number from 0 to 1).\n'
            f"Imaging modality: {modality}\n"
            f"Clinical context: {symptoms or 'not provided'}"
        )

    @staticmethod
    def _parse_result(raw_response: str) -> dict[str, Any]:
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
        raise ValueError("MedGemma did not return a valid JSON object.")
