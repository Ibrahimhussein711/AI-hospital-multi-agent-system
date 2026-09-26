"""
MockFinalSummaryAgent.

Engineering Decision: the report (section 9) describes the FINAL summary as
something the Coordinator itself builds ("يبني تقرير حالة نهائي منظم"), not
an independent Agent with its own model. We still expose it behind the same
`Agent` Protocol (`run(FinalSummaryInput) -> FinalSummary`) so that:
  (a) the contract is just as swappable as every other Agent, in case the
      team later wants an LLM-backed summary writer, and
  (b) the aggregation logic lives in one obviously-testable place.

This implementation is intentionally simple aggregation/formatting -- it does
NOT invent a diagnosis; it only reshapes whatever the upstream Agents already
produced (report: no autonomous medical decision).
"""

from __future__ import annotations

from agents.base import AgentError
from schemas.agent_io import FinalSummary, FinalSummaryInput, UrgencyLevel


class MockFinalSummaryAgent:
    def __init__(self, fail: bool = False):
        self.fail = fail

    def run(self, data: FinalSummaryInput) -> FinalSummary:
        if self.fail:
            raise AgentError("MockFinalSummaryAgent: simulated failure")

        priority = data.triage.urgency_level if data.triage else UrgencyLevel.MODERATE

        findings_parts = []
        if data.lab:
            findings_parts.append(data.lab.summary)
        if data.radiology:
            findings_parts.append(data.radiology.preliminary_findings)
        if data.clinical_reasoning:
            findings_parts.append(data.clinical_reasoning.uncertainty_notes)
        findings = " | ".join(p for p in findings_parts if p) or "No findings available."

        differentials = (
            data.clinical_reasoning.differential_possibilities
            if data.clinical_reasoning
            else []
        )

        evidence = []
        for d in differentials:
            evidence.extend(d.supporting_evidence)

        references = data.rag.cited_snippets if data.rag else []

        return FinalSummary(
            priority=priority,
            findings=findings,
            differential_possibilities=differentials,
            supporting_evidence=evidence,
            medical_references=references,
            conflicts=data.conflicts,
        )
