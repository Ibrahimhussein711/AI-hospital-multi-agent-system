from __future__ import annotations

import json
from typing import Any

from app.agents.base import BaseAgent
from app.agents.medical_rag.schemas import MedicalRagResult
from app.models.groq_client import QwenClient, QwenUnavailableError
from app.rag.retriever import MedicalRetriever
from app.schemas.common import AgentResult, ErrorCode, now
from app.utils.prompt_compaction import compact_documents, compact_reasoning

RAG_SYNTHESIS_SYSTEM_PROMPT = (
    "# TASK: rag_synthesis\n"
    "You are a medical evidence synthesis assistant. You are given clinical reasoning "
    "and a set of retrieved reference passages from approved clinical guidelines. "
    "Summarize, in 2-4 sentences, how the retrieved evidence relates to the clinical reasoning. "
    "Explicitly cite source guidelines by issuing organization and guideline version (e.g. 2026 Surviving Sepsis Campaign, 2026 AHA/ACC PE Guideline). "
    "Do not state a diagnosis. If no evidence was retrieved, say so plainly."
)


class MedicalRagAgent(BaseAgent):
    name = "medical_rag"

    def __init__(self, retriever: MedicalRetriever, qwen_client: QwenClient,
                 max_retries: int = 2, retry_backoff_seconds: float = 0.5):
        self._retriever = retriever
        self._qwen = qwen_client
        self.max_retries = max_retries
        self.retry_backoff_seconds = retry_backoff_seconds

    def _run(self, payload: dict[str, Any]) -> AgentResult:
        started = now()
        reasoning = payload.get("clinical_reasoning")
        if not reasoning:
            return AgentResult.fail(
                self.name, ErrorCode.EMPTY_INPUT, "clinical_reasoning is required before RAG retrieval.",
                started_at=started,
            )

        patient_data = payload.get("patient_data") or {}
        query = self._build_query(reasoning, patient_data)

        # Detect condition filter if clear
        suspected_pathways = reasoning.get("suspected_pathways", [])
        condition_filter = suspected_pathways[0] if (len(suspected_pathways) == 1) else None

        try:
            # Query approved guidelines only
            documents = self._retriever.retrieve(
                query=query,
                condition=condition_filter,
                allowed_agent="clinical_reasoning_agent",
                governance_status="approved",
            )
            # If strictly filtered by condition returned 0, retrieve broadly across approved guidelines
            if not documents and condition_filter:
                documents = self._retriever.retrieve(
                    query=query,
                    governance_status="approved",
                )
        except Exception as exc:  # noqa: BLE001 - vector store connectivity issues
            return AgentResult.fail(self.name, ErrorCode.RETRIEVAL_FAILED, str(exc), recoverable=True, started_at=started)

        try:
            synthesis = self._synthesize(reasoning, documents)
        except QwenUnavailableError as exc:
            return AgentResult.fail(self.name, ErrorCode.MODEL_UNAVAILABLE, str(exc), recoverable=True, started_at=started)

        result = MedicalRagResult(query=query, documents=documents, synthesis=synthesis)
        partial = len(documents) == 0
        return AgentResult.ok(
            self.name, result.model_dump(mode="json"), model_used=self._qwen.name, started_at=started, partial=partial
        )

    def _build_query(self, reasoning: dict[str, Any], patient_data: dict[str, Any]) -> str:
        parts = list(reasoning.get("key_findings", []))
        parts.extend(patient_data.get("symptoms", []))
        return "; ".join(parts) or reasoning.get("clinical_reasoning", "")

    def _synthesize(self, reasoning: dict[str, Any], documents: list[dict[str, Any]]) -> str:
        if not documents:
            return "No relevant reference documents were retrieved from the knowledge base for this case."
        user_prompt = json.dumps({
            "clinical_reasoning": compact_reasoning(reasoning),
            "retrieved_documents": compact_documents(documents),
        })
        return self._qwen.generate(RAG_SYNTHESIS_SYSTEM_PROMPT, user_prompt, max_tokens=300)
