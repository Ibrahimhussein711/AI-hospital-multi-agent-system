"""MockRadiologyAgent -- stands in for the real Radiology / Medical Imaging
Agent. Report is explicit that this Agent only ever produces PRELIMINARY,
non-diagnostic findings with a confidence score -- the mock mirrors that
shape even though it does no real image analysis."""

from __future__ import annotations

from agents.base import AgentError
from schemas.agent_io import RadiologyInput, RadiologyOutput


class MockRadiologyAgent:
    def __init__(self, fail: bool = False, return_invalid: bool = False):
        self.fail = fail
        self.return_invalid = return_invalid

    def run(self, data: RadiologyInput) -> RadiologyOutput:
        if self.fail:
            raise AgentError("MockRadiologyAgent: simulated failure")
        if self.return_invalid:
            return {"wrong_field": "invalid"}  # type: ignore[return-value]

        return RadiologyOutput(
            preliminary_findings=(
                f"[MOCK] non-diagnostic preliminary read of {data.modality} "
                f"image '{data.image_reference}'. Recommend specialist review."
            ),
            confidence=0.55,
            regions_of_interest=["lower-left-lobe (mock)"],
        )
