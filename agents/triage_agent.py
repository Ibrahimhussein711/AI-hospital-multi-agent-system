"""Real Triage Agent implementation.

Connects the MedGemma-powered Triage Agent (app/agents/triage/agent.py)
to the Orchestrator's TriageInput / TriageOutput contract.
"""

from __future__ import annotations

from typing import Any

from app.agents.triage.agent import TriageAgent as AppTriageAgent
from app.config import Settings, get_settings
from app.models.medgemma import build_medgemma_client
from app.schemas.common import AgentStatus
from schemas.agent_io import TriageInput, TriageOutput, UrgencyLevel
from agents.base import AgentError


_URGENCY_MAP = {
    "emergency": UrgencyLevel.CRITICAL,
    "urgent": UrgencyLevel.HIGH,
    "non_urgent": UrgencyLevel.LOW,
}


class RealTriageAgent:
    """Production Triage Agent backed by MedGemma (or demo offline fallback)."""

    def __init__(self, settings: Settings | None = None):
        settings = settings or get_settings()
        medgemma = build_medgemma_client(settings)
        self._agent = AppTriageAgent(
            medgemma_client=medgemma,
            max_retries=settings.agent_max_retries,
            retry_backoff_seconds=settings.agent_retry_backoff_seconds,
        )

    def run(self, data: TriageInput) -> TriageOutput:
        symptoms_list = [s.strip() for s in data.symptoms.split(",") if s.strip()]
        payload = {
            "patient_data": {
                "symptoms": symptoms_list,
                "vital_signs": data.vital_signs,
                "free_text_notes": data.medical_history,
            }
        }
        res = self._agent.run(payload)
        if res.status == AgentStatus.ERROR:
            err_msg = res.errors[0].message if res.errors else "Triage agent error"
            raise AgentError(err_msg)

        data_dict = res.data or {}
        urgency_raw = data_dict.get("urgency", "non_urgent")
        mapped_urgency = _URGENCY_MAP.get(urgency_raw, UrgencyLevel.MODERATE)

        structured_symptoms = data_dict.get("symptoms", symptoms_list)
        reasoning = data_dict.get("reasoning", "")
        missing = data_dict.get("missing_information", [])
        notes = f"{reasoning} Missing info: {', '.join(missing)}" if missing else reasoning

        return TriageOutput(
            urgency_level=mapped_urgency,
            structured_symptoms=structured_symptoms,
            recommended_path=f"Immediate evaluation path: {urgency_raw.upper()}",
            notes=notes,
        )
