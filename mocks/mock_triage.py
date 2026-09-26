"""
MockTriageAgent -- stands in for the real Triage Agent.

Contract: TriageInput -> TriageOutput (schemas/agent_io.py).
No real medical intelligence: uses a trivial keyword heuristic just so the
demo/tests produce plausibly-different urgency levels. The real Agent
(report: "يحلل الأعراض والعالمات الحيوية باستخدام LLM") will replace the body
of `run` only -- the signature stays identical.
"""

from __future__ import annotations

from agents.base import AgentError
from schemas.agent_io import TriageInput, TriageOutput, UrgencyLevel

_HIGH_URGENCY_KEYWORDS = ("chest pain", "shortness of breath", "severe bleeding")


class MockTriageAgent:
    def __init__(self, fail: bool = False, return_invalid: bool = False):
        self.fail = fail
        self.return_invalid = return_invalid

    def run(self, data: TriageInput) -> TriageOutput:
        if self.fail:
            raise AgentError("MockTriageAgent: simulated failure")
        if self.return_invalid:
            # Deliberately return something that will NOT satisfy
            # TriageOutput, to exercise schema-validation error handling.
            return {"wrong_field": "invalid"}  # type: ignore[return-value]

        symptoms_lower = data.symptoms.lower()
        urgency = (
            UrgencyLevel.HIGH
            if any(k in symptoms_lower for k in _HIGH_URGENCY_KEYWORDS)
            else UrgencyLevel.MODERATE
        )
        return TriageOutput(
            urgency_level=urgency,
            structured_symptoms=[s.strip() for s in data.symptoms.split(",")],
            recommended_path="lab_and_imaging" if urgency == UrgencyLevel.HIGH else "standard",
            notes="[MOCK] heuristic triage, not clinically validated.",
        )
