"""MockClinicalReasoningAgent -- stands in for the real Clinical Reasoning
Agent. Must degrade gracefully when lab/radiology are missing (report:
symptoms-only case must still produce *something*)."""

from __future__ import annotations

from agents.base import AgentError
from schemas.agent_io import (
    ClinicalReasoningInput,
    ClinicalReasoningOutput,
    DifferentialPossibility,
)


class MockClinicalReasoningAgent:
    def __init__(self, fail: bool = False, return_invalid: bool = False):
        self.fail = fail
        self.return_invalid = return_invalid

    def run(self, data: ClinicalReasoningInput) -> ClinicalReasoningOutput:
        if self.fail:
            raise AgentError("MockClinicalReasoningAgent: simulated failure")
        if self.return_invalid:
            return {"wrong_field": "invalid"}  # type: ignore[return-value]

        evidence = [f"triage:{data.triage.urgency_level.value}"]
        if data.lab:
            evidence.append(f"lab_abnormal_count:{len(data.lab.abnormal_values)}")
        if data.radiology:
            evidence.append(f"radiology_confidence:{data.radiology.confidence}")

        possibilities = [
            DifferentialPossibility(
                condition="[MOCK] condition A",
                confidence=0.6 if data.lab or data.radiology else 0.3,
                supporting_evidence=evidence,
            )
        ]
        return ClinicalReasoningOutput(
            differential_possibilities=possibilities,
            uncertainty_notes=(
                "[MOCK] limited evidence available; confidence is low."
                if not (data.lab or data.radiology)
                else "[MOCK] reasoning based on available lab/imaging evidence."
            ),
            requires_rag_support=True,
        )
