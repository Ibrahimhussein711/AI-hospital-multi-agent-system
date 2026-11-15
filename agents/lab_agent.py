"""Real Laboratory Agent implementation.

Connects the deterministic reference-range and MedGemma-powered Lab Agent
(app/agents/lab/agent.py) to the Orchestrator's LabInput / LabOutput contract.
"""

from __future__ import annotations

from typing import Any

from app.agents.lab.agent import LabAgent as AppLabAgent
from app.config import Settings, get_settings
from app.models.medgemma import build_medgemma_client
from app.schemas.common import AgentStatus
from schemas.agent_io import AbnormalValue, LabInput, LabOutput
from agents.base import AgentError


class RealLabAgent:
    """Production Laboratory Agent with deterministic lab validation."""

    def __init__(self, settings: Settings | None = None):
        settings = settings or get_settings()
        medgemma = build_medgemma_client(settings)
        self._agent = AppLabAgent(
            medgemma_client=medgemma,
            max_retries=settings.agent_max_retries,
            retry_backoff_seconds=settings.agent_retry_backoff_seconds,
        )

    def run(self, data: LabInput) -> LabOutput:
        lab_results = []
        for test_name, val in data.tests.items():
            lab_results.append({
                "test": test_name,
                "value": val,
            })

        payload = {
            "patient_data": {
                "lab_results": lab_results,
            }
        }
        res = self._agent.run(payload)
        if res.status == AgentStatus.ERROR:
            err_msg = res.errors[0].message if res.errors else "Lab agent error"
            raise AgentError(err_msg)

        data_dict = res.data or {}
        abnormal_list = []
        for ab in data_dict.get("abnormal_results", []):
            abnormal_list.append(
                AbnormalValue(
                    test_name=ab.get("test", "Unknown"),
                    value=float(ab.get("value", 0.0)),
                    reference_range=ab.get("reference_range", "N/A"),
                    significance=ab.get("status", "abnormal"),
                )
            )

        summary = data_dict.get("interpretation", "Laboratory tests analyzed.")

        return LabOutput(
            abnormal_values=abnormal_list,
            summary=summary,
        )
