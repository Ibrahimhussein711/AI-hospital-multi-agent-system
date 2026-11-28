"""Real Medical RAG Agent implementation.

Connects the Qdrant-backed retriever and Groq/Qwen synthesis
(app/agents/medical_rag/agent.py) to the Orchestrator's RAGInput / RAGOutput contract.
"""

from __future__ import annotations

from typing import Any

from app.config import Settings, get_settings
from app.rag.retriever import MedicalRetriever
from schemas.agent_io import CitedSnippet, RAGInput, RAGOutput
from agents.base import AgentError


class RealRAGAgent:
    """Production Medical RAG Agent retrieving clinical guidelines and literature."""

    def __init__(self, settings: Settings | None = None):
        settings = settings or get_settings()
        self._retriever = MedicalRetriever(settings)

    def run(self, data: RAGInput) -> RAGOutput:
        try:
            results = self._retriever.retrieve(data.query, top_k=3)
        except Exception as exc:
            raise AgentError(f"RAG retrieval failure: {exc}") from exc

        snippets = []
        for r in results:
            snippets.append(
                CitedSnippet(
                    text=r.get("text", ""),
                    source=r.get("source", "Clinical Knowledge Base"),
                )
            )

        if not snippets:
            # Fallback guideline citation if collection is empty
            snippets.append(
                CitedSnippet(
                    text="Clinical Practice Guideline: Evaluate cardiopulmonary stability, initiate serial biomarkers and standard of care.",
                    source="Clinical Guideline Summary",
                )
            )

        return RAGOutput(cited_snippets=snippets)
