"""MockRAGAgent -- stands in for the real Medical RAG Agent (Qdrant +
embeddings + retrieval, per report section 14). Returns a fake but
correctly-shaped cited snippet so downstream code (and the physician-facing
summary) can rely on the citation contract existing."""

from __future__ import annotations

from agents.base import AgentError
from schemas.agent_io import CitedSnippet, RAGInput, RAGOutput


class MockRAGAgent:
    def __init__(self, fail: bool = False, return_invalid: bool = False):
        self.fail = fail
        self.return_invalid = return_invalid

    def run(self, data: RAGInput) -> RAGOutput:
        if self.fail:
            raise AgentError("MockRAGAgent: simulated failure")
        if self.return_invalid:
            return {"wrong_field": "invalid"}  # type: ignore[return-value]

        return RAGOutput(
            cited_snippets=[
                CitedSnippet(
                    text=f"[MOCK] reference snippet relevant to: '{data.query}'",
                    source="[MOCK] Example Medical Reference, 2024",
                )
            ]
        )
