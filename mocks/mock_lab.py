"""MockLabAgent -- stands in for the real Laboratory Analysis Agent."""

from __future__ import annotations

from agents.base import AgentError
from schemas.agent_io import AbnormalValue, LabInput, LabOutput

# Trivial "reference ranges" just for the mock to flag something as abnormal.
_REFERENCE_RANGES: dict[str, tuple[float, float]] = {
    "wbc": (4.0, 11.0),
    "troponin": (0.0, 0.04),
    "crp": (0.0, 10.0),
}


class MockLabAgent:
    def __init__(self, fail: bool = False, return_invalid: bool = False):
        self.fail = fail
        self.return_invalid = return_invalid

    def run(self, data: LabInput) -> LabOutput:
        if self.fail:
            raise AgentError("MockLabAgent: simulated failure")
        if self.return_invalid:
            return {"wrong_field": "invalid"}  # type: ignore[return-value]

        abnormal = []
        for test_name, value in data.tests.items():
            low, high = _REFERENCE_RANGES.get(test_name, (float("-inf"), float("inf")))
            if value < low or value > high:
                abnormal.append(
                    AbnormalValue(
                        test_name=test_name,
                        value=value,
                        reference_range=f"{low}-{high}",
                        significance="[MOCK] flagged as out of reference range.",
                    )
                )
        return LabOutput(
            abnormal_values=abnormal,
            summary=f"[MOCK] {len(abnormal)} abnormal value(s) out of {len(data.tests)} tests.",
        )
