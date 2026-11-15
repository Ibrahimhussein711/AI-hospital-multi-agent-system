"""Real Final Summary Agent implementation.

Synthesizes Triage, Lab, Radiology, Clinical Reasoning, and RAG outputs
into the final structured Physician Case Summary.
"""

from __future__ import annotations

from typing import Any

from app.config import Settings, get_settings
from app.models.groq_client import build_qwen_client
from schemas.agent_io import (
    CitedSnippet,
    DifferentialPossibility,
    FinalSummary,
    FinalSummaryInput,
    UrgencyLevel,
)
from agents.base import AgentError


class RealFinalSummaryAgent:
    """Production Final Synthesis Agent backed by Groq/Qwen or demo synthesizer."""

    def __init__(self, settings: Settings | None = None):
        settings = settings or get_settings()
        self._qwen = build_qwen_client(settings)

    def run(self, data: FinalSummaryInput) -> FinalSummary:
        priority = data.triage.urgency_level if data.triage else UrgencyLevel.MODERATE

        findings_parts = []
        if data.triage:
            findings_parts.append(f"Triage Urgency: {data.triage.urgency_level.value.upper()}. {data.triage.notes}")
        if data.lab:
            findings_parts.append(f"Lab Evaluation: {data.lab.summary}")
        if data.radiology:
            findings_parts.append(f"Radiology Evaluation: {data.radiology.preliminary_findings}")

        findings = " | ".join(findings_parts) if findings_parts else "Complete patient workup evaluated."

        differentials = (
            data.clinical_reasoning.differential_possibilities
            if data.clinical_reasoning
            else []
        )

        evidence = []
        if data.lab:
            for ab in data.lab.abnormal_values:
                evidence.append(f"Abnormal {ab.test_name}: {ab.value} (ref: {ab.reference_range})")
        if data.radiology:
            evidence.append(f"Imaging findings: {data.radiology.preliminary_findings}")

        references = data.rag.cited_snippets if data.rag else []

        conflicts = list(data.conflicts)

        return FinalSummary(
            priority=priority,
            findings=findings,
            differential_possibilities=differentials,
            supporting_evidence=evidence,
            medical_references=references,
            conflicts=conflicts,
            confidence_note=(
                "This is an automated clinical decision-support recommendation only. "
                "The final diagnostic and therapeutic decision rests with the attending physician."
            ),
        )
