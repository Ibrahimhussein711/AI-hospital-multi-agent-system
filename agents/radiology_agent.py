"""Real Radiology Agent implementation.

Connects the Radiology Agent with image validation and MedGemma findings
(app/agents/radiology/agent.py) to the Orchestrator's RadiologyInput / RadiologyOutput contract.
"""

from __future__ import annotations

from typing import Any

from app.agents.radiology.agent import RadiologyAgent as AppRadiologyAgent
from app.config import Settings, get_settings
from app.models.medgemma import build_medgemma_client
from app.schemas.common import AgentStatus
from schemas.agent_io import RadiologyInput, RadiologyOutput
from agents.base import AgentError


class RealRadiologyAgent:
    """Production Radiology Agent with preprocessing and findings extraction."""

    def __init__(self, settings: Settings | None = None):
        settings = settings or get_settings()
        medgemma = build_medgemma_client(settings)
        self._agent = AppRadiologyAgent(
            medgemma_client=medgemma,
            max_retries=settings.agent_max_retries,
            retry_backoff_seconds=settings.agent_retry_backoff_seconds,
        )

    def run(self, data: RadiologyInput) -> RadiologyOutput:
        payload = {
            "patient_data": {
                "has_imaging": True,
                "imaging_modality": data.modality,
                "image_reference": data.image_reference,
            }
        }
        res = self._agent.run(payload)
        if res.status == AgentStatus.ERROR:
            err_msg = res.errors[0].message if res.errors else "Radiology agent error"
            raise AgentError(err_msg)

        data_dict = res.data or {}
        findings_val = data_dict.get("impression") or data_dict.get("findings")
        if isinstance(findings_val, list):
            findings = "; ".join(findings_val) if findings_val else "No acute radiographic abnormalities observed."
        else:
            findings = str(findings_val or "Preliminary imaging review completed.")

        confidence = float(data_dict.get("confidence", 0.7))
        # Ensure confidence is clamped between 0.0 and 1.0
        confidence = max(0.0, min(1.0, confidence))

        roi = data_dict.get("regions_of_interest", [])
        if not roi:
            roi = ["Thoracic cavity / lung fields"] if data.modality.lower() == "x-ray" else ["Target region"]

        return RadiologyOutput(
            preliminary_findings=findings,
            confidence=confidence,
            regions_of_interest=roi,
        )
