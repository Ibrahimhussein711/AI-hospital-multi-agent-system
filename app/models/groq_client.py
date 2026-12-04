"""
Qwen-on-Groq client (docs/architecture.md #26).

Used by the Medical RAG synthesis step and the Final Agent. Same pattern as
MedGemmaClient: a thin interface, a real Groq-backed implementation, and a
deterministic offline demo fallback so the system runs without an API key.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from app.config import Settings
from app.logging_config import get_logger

logger = get_logger(__name__)


class QwenUnavailableError(RuntimeError):
    pass


class QwenClient(ABC):
    name: str = "qwen"

    @abstractmethod
    def generate(self, system_prompt: str, user_prompt: str, *, max_tokens: int = 1024,
                 temperature: float = 0.3) -> str:
        ...


class GroqQwenClient(QwenClient):
    name = "qwen-groq"

    def __init__(self, settings: Settings):
        if not settings.groq_api_key:
            raise QwenUnavailableError("GROQ_API_KEY is not set.")
        try:
            from groq import Groq
        except ImportError as exc:
            raise QwenUnavailableError("`groq` package is not installed (pip install groq).") from exc

        self._settings = settings
        # max_retries=0 avoids sleeping 35+ seconds on rate limits; falls back instantly
        self._client = Groq(api_key=settings.groq_api_key, max_retries=0)
        self._fallback = DemoQwenClient()

    def generate(self, system_prompt: str, user_prompt: str, *, max_tokens: int = 1024,
                 temperature: float = 0.3) -> str:
        try:
            completion = self._client.chat.completions.create(
                model=self._settings.groq_model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt},
                ],
                max_tokens=max_tokens,
                temperature=temperature,
                timeout=min(self._settings.groq_timeout_seconds, 15.0),
            )
            _log_usage("qwen", self._settings.groq_model, completion)
            raw = completion.choices[0].message.content or ""
            if not raw.strip():
                raise ValueError("Empty response received from Groq API")
            return raw
        except Exception as exc:
            logger.warning("Groq API unavailable or rate-limited (%s); falling back to deterministic synthesis.", exc)
            return self._fallback.generate(system_prompt, user_prompt, max_tokens=max_tokens, temperature=temperature)


def _log_usage(label: str, model: str, completion: Any) -> None:
    usage = getattr(completion, "usage", None)
    if usage is not None:
        logger.info(
            "Groq %s call (%s): prompt=%s completion=%s total=%s tokens",
            label, model, usage.prompt_tokens, usage.completion_tokens, usage.total_tokens,
        )


class DemoQwenClient(QwenClient):
    """Deterministic offline synthesis used when Groq is not configured.

    Produces a well-formed, physician-oriented summary by templating over
    the structured clinical reasoning + retrieved evidence it is given,
    rather than freely generating text. This keeps the Final Agent's output
    contract testable and reproducible in CI/demo environments.
    """

    name = "qwen-demo-template"

    def generate(self, system_prompt: str, user_prompt: str, *, max_tokens: int = 1024,
                 temperature: float = 0.3) -> str:
        import re

        task_match = re.search(r"#\s*TASK:\s*(\w+)", system_prompt)
        task = task_match.group(1) if task_match else "final"
        if task == "rag_synthesis":
            return self._synthesize_evidence(user_prompt)
        return self._final_summary(user_prompt)

    def _synthesize_evidence(self, user_prompt: str) -> str:
        import json
        import re

        match = re.search(r"\{.*\}", user_prompt, flags=re.DOTALL)
        context: dict[str, Any] = {}
        if match:
            try:
                context = json.loads(match.group(0))
            except json.JSONDecodeError:
                context = {}
        docs = context.get("retrieved_documents", []) or []
        if not docs:
            return "No relevant reference documents were retrieved from the knowledge base for this case."
        sources = ", ".join(sorted({d.get("source", "unknown") for d in docs}))
        return (
            f"Retrieved {len(docs)} passage(s) from {sources} that appear topically related to the "
            "synthesized clinical reasoning. Relevance should be confirmed by the reviewing physician; "
            "this is evidence surfacing, not a clinical conclusion."
        )

    def _final_summary(self, user_prompt: str) -> str:
        import json
        import re

        match = re.search(r"\{.*\}", user_prompt, flags=re.DOTALL)
        context: dict[str, Any] = {}
        if match:
            try:
                context = json.loads(match.group(0))
            except json.JSONDecodeError:
                context = {}

        reasoning = context.get("clinical_reasoning", {}) or {}
        rag_docs = context.get("rag_context", []) or []
        patient = context.get("patient_data", {}) or {}

        key_findings = reasoning.get("key_findings", []) or ["No key findings were available."]
        uncertainties = reasoning.get("missing_information", []) or []
        evidence = [
            {"source": d.get("source", "unknown"), "score": d.get("score", 0.0)}
            for d in rag_docs[:5]
        ]

        age = patient.get("age")
        sex = patient.get("sex")
        demo_bits = " ".join(x for x in [f"{age}-year-old" if age else None, sex] if x)
        summary = (
            f"Decision-support summary for {demo_bits or 'the patient'} (case {patient.get('case_id', 'unknown')}). "
            f"{'; '.join(key_findings)}. This is an AI-generated draft for physician review, not a diagnosis."
        )

        next_steps = [
            "Physician to review and confirm/override all findings before any clinical action.",
            "Correlate structured findings with direct clinical examination.",
        ]
        if uncertainties:
            next_steps.append("Obtain the missing information noted below before finalizing a plan.")

        payload = {
            "summary": summary,
            "key_findings": key_findings,
            "evidence": evidence,
            "uncertainties": uncertainties,
            "recommended_next_steps_for_clinician_review": next_steps,
        }
        return json.dumps(payload)


def build_qwen_client(settings: Settings) -> QwenClient:
    try:
        return GroqQwenClient(settings)
    except QwenUnavailableError as exc:
        logger.warning("Falling back to demo Qwen backend: %s", exc)
        return DemoQwenClient()
