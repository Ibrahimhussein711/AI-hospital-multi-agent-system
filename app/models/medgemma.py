"""
MedGemma client abstraction (docs/triage.md Task 3).

Business logic (Triage, Lab, Clinical Reasoning agents) must depend only on
`MedGemmaClient.generate(prompt) -> str`. It must never know or care which
backend actually produced the text. Four backends are supported:

  * "demo"              deterministic, offline, heuristic responses used by
                         default so the whole system runs with no GPU, no
                         API key, and no network access. This is the
                         recommendation added on top of the original plan:
                         it makes the project immediately runnable/demoable.
  * "huggingface_local"  runs google/medgemma-4b-it locally via `transformers`.
  * "huggingface_api"    calls the HF Inference API / a dedicated endpoint.
  * "ollama"              calls a local Ollama server running a MedGemma GGUF.

Swap backends purely via environment variables (MEDGEMMA_BACKEND=...);
no code changes are required elsewhere in the system.
"""

from __future__ import annotations

import json
import re
import threading
from abc import ABC, abstractmethod
from typing import Any

from app.config import Settings
from app.logging_config import get_logger
from app.utils.json_extract import extract_json

logger = get_logger(__name__)


class MedGemmaUnavailableError(RuntimeError):
    """Raised when the configured MedGemma backend cannot serve a request."""


class MedGemmaClient(ABC):
    """Common interface every backend implements."""

    name: str = "medgemma"
    supports_vision: bool = False

    @abstractmethod
    def generate(self, prompt: str, *, max_tokens: int = 512, temperature: float = 0.2) -> str:
        """Return raw model text for `prompt`. Raise MedGemmaUnavailableError on failure."""

    def generate_with_image(
        self,
        prompt: str,
        image_bytes: bytes,
        *,
        max_tokens: int = 512,
        temperature: float = 0.2,
    ) -> str:
        """Generate text grounded in image pixel bytes (falls back to text-only if unsupported)."""
        return self.generate(prompt, max_tokens=max_tokens, temperature=temperature)

    def generate_json(self, prompt: str, *, max_tokens: int = 512, temperature: float = 0.1) -> dict[str, Any]:
        """Generate text and best-effort parse it as JSON.

        Model output is not always clean JSON (extra prose, markdown fences),
        so this extracts the first top-level {...} block before parsing.
        Raises `ValueError` if no JSON object can be recovered - callers
        (agents) turn that into a MALFORMED_MODEL_OUTPUT AgentError rather
        than letting an exception escape.
        """
        raw = self.generate(prompt, max_tokens=max_tokens, temperature=temperature)
        return extract_json(raw)


# ---------------------------------------------------------------------------
# Demo backend
# ---------------------------------------------------------------------------

class DemoMedGemmaClient(MedGemmaClient):
    """Deterministic offline stand-in for MedGemma.

    Implements a small, transparent rule engine over the same clinical
    prompts the real model would receive, so the full multi-agent pipeline
    can be exercised (and unit-tested) without any model weights, GPU, or
    network access. Every response is valid JSON matching the schema the
    calling agent expects, generated from keyword/threshold heuristics
    rather than free-text generation. It is intentionally simple: it exists
    to make orchestration, validation, and the UI demonstrable end-to-end,
    not to make clinical judgements.
    """

    name = "medgemma-demo-heuristic"

    RED_FLAG_PATTERNS: dict[str, list[str]] = {
        "severe chest pain / possible acute coronary syndrome": ["chest pain", "crushing chest", "chest pressure"],
        "possible stroke": ["facial droop", "slurred speech", "sudden weakness", "one-sided weakness", "stroke"],
        "severe respiratory distress": ["can't breathe", "severe shortness of breath", "gasping", "cyanosis"],
        "severe bleeding": ["severe bleeding", "hemorrhage", "vomiting blood", "coughing blood"],
        "loss of consciousness": ["fainted", "passed out", "loss of consciousness", "unresponsive"],
        "anaphylaxis / severe allergic reaction": ["throat swelling", "anaphyla", "severe allergic"],
        "sepsis warning signs": ["high fever", "confusion", "very low blood pressure"],
    }

    def generate(self, prompt: str, *, max_tokens: int = 512, temperature: float = 0.2) -> str:
        # The demo backend routes on a `# TASK: <name>` marker that every
        # prompts.py in this project includes, so it can return a
        # task-appropriate structured response instead of generic text.
        task_match = re.search(r"#\s*TASK:\s*(\w+)", prompt)
        task = task_match.group(1) if task_match else "generic"
        handler = getattr(self, f"_handle_{task}", self._handle_generic)
        return json.dumps(handler(prompt))

    # -- task handlers ----------------------------------------------------

    def _handle_triage(self, prompt: str) -> dict[str, Any]:
        lowered = prompt.lower()
        red_flags = [label for label, kws in self.RED_FLAG_PATTERNS.items() if any(k in lowered for k in kws)]
        symptoms = _extract_field_list(prompt, "symptoms")

        low_spo2 = _find_number_near(lowered, "oxygen_saturation")
        high_hr = _find_number_near(lowered, "heart_rate")

        if red_flags or (low_spo2 is not None and low_spo2 < 92) or (high_hr is not None and high_hr > 130):
            urgency = "emergency"
        elif symptoms:
            urgency = "urgent" if len(symptoms) >= 2 else "non_urgent"
        else:
            urgency = "non_urgent"

        missing = []
        for field in ("age", "duration", "vital_signs"):
            if f'"{field}": null' in prompt or f"'{field}': None" in prompt or f'"{field}": []' in prompt:
                missing.append(field)

        reasoning = (
            f"{len(symptoms)} reported symptom(s) reviewed against known red-flag patterns; "
            f"{len(red_flags)} red-flag pattern(s) matched."
        )
        return {
            "urgency": urgency,
            "symptoms": symptoms or ["unspecified — insufficient detail provided"],
            "red_flags": red_flags,
            "missing_information": missing,
            "reasoning": reasoning,
            "confidence": 0.55 if not red_flags else 0.72,
        }

    def _handle_lab(self, prompt: str) -> dict[str, Any]:
        # Lab agent already computes status deterministically; the model's
        # job here is contextual interpretation of the *set* of abnormal
        # findings, so the demo handler summarizes what it was given.
        abnormal = _extract_field_list(prompt, "abnormal_tests")
        if not abnormal:
            return {"interpretation": "No abnormal values were provided for contextual interpretation.",
                     "possible_significance": [], "confidence": 0.6}
        significance = [f"{t}: pattern consistent with a non-specific abnormality; correlate clinically" for t in abnormal]
        return {
            "interpretation": f"{len(abnormal)} abnormal result(s) reviewed in the context of the reported symptoms.",
            "possible_significance": significance,
            "confidence": 0.6,
        }

    def _handle_reasoning(self, prompt: str) -> dict[str, Any]:
        has_triage = '"triage_result": null' not in prompt
        has_lab = '"lab_result": null' not in prompt
        # A "no image provided" radiology result is not a finding to incorporate.
        rad_ran = '"radiology_result": null' not in prompt
        no_image = '"image_present": false' in prompt
        key_findings = []
        if has_triage:
            key_findings.append("Triage findings incorporated.")
        if has_lab:
            key_findings.append("Laboratory findings incorporated.")
        if rad_ran and not no_image:
            key_findings.append("Radiology findings incorporated.")
        missing = [] if (has_triage and has_lab and rad_ran) else ["one or more upstream agent results were unavailable"]
        if no_image:
            missing.append("No imaging was provided for this case.")
        return {
            "key_findings": key_findings or ["Insufficient upstream data to synthesize findings."],
            "supporting_evidence": [],
            "conflicting_information": [],
            "missing_information": missing,
            "clinical_reasoning": (
                "Synthesized from available triage, laboratory, and radiology outputs. "
                "This reasoning is a decision-support aid and does not constitute a diagnosis."
            ),
            "confidence": 0.55,
        }

    def _handle_radiology(self, prompt: str) -> dict[str, Any]:
        match = re.search(r"modality:\s*([^,]+),\s*width:\s*(\d+),\s*height:\s*(\d+)", prompt)
        if match:
            modality = match.group(1).strip()
            dimensions = f"{match.group(2)}x{match.group(3)}px"
        else:
            modality, dimensions = "unspecified", "unknown dimensions"
        return {
            "findings": [
                f"Image received ({modality}, {dimensions}). Pixel-level analysis requires a "
                "configured multimodal/CV backend."
            ],
            "impression": (
                "Radiology review pending qualified model configuration; "
                "treat as non-diagnostic placeholder."
            ),
            "confidence": 0.3,
        }

    def _handle_generic(self, prompt: str) -> dict[str, Any]:
        return {"note": "demo backend received an unrecognized task", "confidence": 0.0}


def _extract_field_list(prompt: str, field: str) -> list[str]:
    # Prompts place the instructions/schema example before the actual patient
    # JSON, so the last matching field is the data (not the example).
    matches = list(re.finditer(rf'"{field}"\s*:\s*\[(.*?)\]', prompt, flags=re.DOTALL))
    if not matches:
        return []
    items = re.findall(r'"([^"]+)"', matches[-1].group(1))
    return items


def _find_number_near(text: str, field: str) -> float | None:
    match = re.search(rf'{field}"?\s*[:=]\s*"?(-?\d+(\.\d+)?)', text)
    if match:
        try:
            return float(match.group(1))
        except ValueError:
            return None
    return None


# ---------------------------------------------------------------------------
# Real backends
# ---------------------------------------------------------------------------

class HuggingFaceLocalMedGemmaClient(MedGemmaClient):
    """Runs MedGemma locally via `transformers`. Requires a GPU for realistic
    latency and requires the model weights to be available (gated on
    HuggingFace; accept the license and `huggingface-cli login` first).
    """

    name = "medgemma-4b-it-local"

    def __init__(self, settings: Settings):
        try:
            import torch  # noqa: F401
            from transformers import AutoModelForCausalLM, AutoTokenizer
        except ImportError as exc:  # pragma: no cover - exercised only when extra installed
            raise MedGemmaUnavailableError(
                "transformers/torch are not installed. Run `pip install -r requirements-local-models.txt`."
            ) from exc

        self._settings = settings
        logger.info("Loading MedGemma weights (%s) — this can take a while on first run.", settings.medgemma_model_id)
        self._tokenizer = AutoTokenizer.from_pretrained(settings.medgemma_model_id)
        self._model = AutoModelForCausalLM.from_pretrained(settings.medgemma_model_id, device_map="auto")

    def generate(self, prompt: str, *, max_tokens: int = 512, temperature: float = 0.2) -> str:
        inputs = self._tokenizer(prompt, return_tensors="pt").to(self._model.device)
        output = self._model.generate(
            **inputs, max_new_tokens=max_tokens, temperature=max(temperature, 1e-4), do_sample=temperature > 0
        )
        text = self._tokenizer.decode(output[0], skip_special_tokens=True)
        return text[len(prompt):].strip() or text


class HuggingFaceApiMedGemmaClient(MedGemmaClient):
    """Calls a hosted HuggingFace Inference endpoint over HTTP."""

    name = "medgemma-4b-it-hf-api"

    def __init__(self, settings: Settings):
        if not settings.huggingface_api_token:
            raise MedGemmaUnavailableError("HUGGINGFACE_API_TOKEN is not set.")
        import httpx

        self._settings = settings
        self._url = settings.huggingface_inference_url or (
            f"https://api-inference.huggingface.co/models/{settings.medgemma_model_id}"
        )
        self._client = httpx.Client(
            headers={"Authorization": f"Bearer {settings.huggingface_api_token}"},
            timeout=settings.medgemma_timeout_seconds,
        )

    def generate(self, prompt: str, *, max_tokens: int = 512, temperature: float = 0.2) -> str:
        import httpx

        try:
            resp = self._client.post(
                self._url,
                json={
                    "inputs": prompt,
                    "parameters": {"max_new_tokens": max_tokens, "temperature": max(temperature, 1e-4)},
                },
            )
            resp.raise_for_status()
        except httpx.TimeoutException as exc:
            raise MedGemmaUnavailableError("MedGemma HF Inference API timed out.") from exc
        except httpx.HTTPError as exc:
            raise MedGemmaUnavailableError(f"MedGemma HF Inference API error: {exc}") from exc

        payload = resp.json()
        if isinstance(payload, list) and payload and "generated_text" in payload[0]:
            return payload[0]["generated_text"]
        raise MedGemmaUnavailableError(f"Unexpected HF Inference API response shape: {payload!r}")


class OllamaMedGemmaClient(MedGemmaClient):
    """Calls a locally-running Ollama server (supports multimodal MedGemma vision)."""

    name = "medgemma-ollama"
    supports_vision = True

    def __init__(self, settings: Settings, *, model: str | None = None, timeout: float | None = None):
        import httpx

        self._settings = settings
        self._model = model or settings.ollama_radiology_model or settings.medgemma_model_id
        self._client = httpx.Client(
            base_url=settings.ollama_base_url,
            timeout=timeout or settings.medgemma_timeout_seconds,
        )

    def generate(self, prompt: str, *, max_tokens: int = 512, temperature: float = 0.2) -> str:
        import httpx

        try:
            resp = self._client.post(
                "/api/generate",
                json={
                    "model": self._model,
                    "prompt": prompt,
                    "stream": False,
                    "keep_alive": "30m",
                    "options": {"num_predict": max_tokens, "temperature": temperature},
                },
            )
            resp.raise_for_status()
        except httpx.TimeoutException as exc:
            raise MedGemmaUnavailableError("Ollama request timed out.") from exc
        except httpx.HTTPError as exc:
            raise MedGemmaUnavailableError(f"Ollama request failed: {exc}") from exc
        return resp.json().get("response", "")

    def generate_with_image(
        self,
        prompt: str,
        image_bytes: bytes,
        *,
        max_tokens: int = 512,
        temperature: float = 0.2,
    ) -> str:
        import base64
        import httpx

        encoded = base64.b64encode(image_bytes).decode("ascii")
        try:
            resp = self._client.post(
                "/api/chat",
                json={
                    "model": self._model,
                    "messages": [
                        {
                            "role": "user",
                            "content": prompt,
                            "images": [encoded],
                        }
                    ],
                    "stream": False,
                    "keep_alive": "30m",
                    "options": {"num_predict": max_tokens, "temperature": temperature},
                },
            )
            resp.raise_for_status()
        except httpx.TimeoutException as exc:
            raise MedGemmaUnavailableError("Ollama vision request timed out.") from exc
        except httpx.HTTPError as exc:
            raise MedGemmaUnavailableError(f"Ollama vision request failed: {exc}") from exc

        content = (resp.json().get("message") or {}).get("content", "")
        if not content:
            raise ValueError("Ollama returned an empty vision response.")
        return content


class GroqMedGemmaClient(MedGemmaClient):
    """Real Groq LLM backend for clinical decision agents (Triage, Lab, Reasoning).

    Automatically activated when GROQ_API_KEY is configured. Falls back seamlessly
    to DemoMedGemmaClient if Groq is temporarily unreachable or rate-limited.
    """

    name = "groq-medgemma"

    def __init__(self, settings: Settings):
        if not settings.groq_api_key:
            raise MedGemmaUnavailableError("GROQ_API_KEY is not configured.")
        try:
            from groq import Groq
        except ImportError as exc:
            raise MedGemmaUnavailableError("`groq` package is not installed.") from exc

        self._settings = settings
        # Match GroqQwenClient: fail fast and let the demo fallback take over
        # instead of sleeping through the SDK's default retry/backoff cycle.
        self._client = Groq(api_key=settings.groq_api_key, max_retries=0)
        self._fallback = DemoMedGemmaClient()
        self._model = settings.groq_agent_model or settings.groq_model
        # Per-thread record of whether the latest call fell back to the demo
        # heuristic, so agents report it in `model_used` instead of claiming
        # Groq produced the output.
        self._state = threading.local()

    @property
    def name(self) -> str:  # type: ignore[override]
        reason = getattr(self._state, "fallback_reason", None)
        if reason:
            return f"demo-fallback (Groq unavailable: {reason})"
        return "groq-medgemma"

    def generate(self, prompt: str, *, max_tokens: int = 1024, temperature: float = 0.2) -> str:
        self._state.fallback_reason = None
        system_prompt = (
            "You are an expert hospital clinical AI agent. "
            "Analyze the medical data provided and respond strictly in valid JSON matching the requested schema. "
            "Do not include any Markdown fences, extra conversational text, or explanations outside the JSON."
        )
        try:
            kwargs: dict[str, Any] = {
                "model": self._model,
                "messages": [
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt},
                ],
                "max_tokens": max(max_tokens, 2048) if self._model.startswith("openai/gpt-oss") else max_tokens,
                "temperature": temperature,
                "timeout": self._settings.groq_timeout_seconds,
            }
            if self._model.startswith("openai/gpt-oss"):
                kwargs["reasoning_effort"] = "low"
                kwargs["response_format"] = {"type": "json_object"}
            completion = self._client.chat.completions.create(**kwargs)
            from app.models.groq_client import _log_usage

            _log_usage("agent", self._model, completion)
            return completion.choices[0].message.content or ""
        except Exception as exc:
            logger.warning("GroqMedGemmaClient generate failed: %s; falling back to demo heuristic", exc)
            self._state.fallback_reason = _short_reason(exc)
            return self._fallback.generate(prompt, max_tokens=max_tokens, temperature=temperature)

    def generate_json(self, prompt: str, *, max_tokens: int = 1024, temperature: float = 0.1) -> dict[str, Any]:
        try:
            raw = self.generate(prompt, max_tokens=max_tokens, temperature=temperature)
            return extract_json(raw)
        except Exception as exc:
            logger.warning("GroqMedGemmaClient JSON extraction failed: %s; using demo fallback", exc)
            self._state.fallback_reason = "malformed JSON output"
            return self._fallback.generate_json(prompt, max_tokens=max_tokens, temperature=temperature)


def _short_reason(exc: Exception) -> str:
    status = getattr(exc, "status_code", None)
    if status == 429:
        return "rate limit"
    if status:
        return f"HTTP {status}"
    if "timeout" in type(exc).__name__.lower():
        return "timeout"
    return type(exc).__name__


def build_medgemma_client(settings: Settings) -> MedGemmaClient:
    backend = settings.medgemma_backend
    try:
        if backend == "groq" and settings.groq_api_key:
            return GroqMedGemmaClient(settings)
        if backend == "huggingface_local":
            return HuggingFaceLocalMedGemmaClient(settings)
        if backend == "huggingface_api":
            return HuggingFaceApiMedGemmaClient(settings)
        if backend == "ollama":
            return OllamaMedGemmaClient(settings)
        # If explicitly not demo mode and groq_api_key is present
        if not settings.demo_mode and settings.groq_api_key:
            return GroqMedGemmaClient(settings)
    except MedGemmaUnavailableError as exc:
        logger.warning("Falling back to demo MedGemma backend: %s", exc)
        return DemoMedGemmaClient()
    return DemoMedGemmaClient()


def build_radiology_vision_client(settings: Settings) -> MedGemmaClient | None:
    """Return a multimodal vision client (Ollama medgemma:4b) for real runs.

    Demo mode always stays fully offline: an image upload must not block on a
    local Ollama server that may not be running. Real image understanding is
    currently provided by Ollama MedGemma vision; configure
    ``OLLAMA_BASE_URL`` and pull ``OLLAMA_RADIOLOGY_MODEL`` before setting
    ``DEMO_MODE=false``.
    """
    if settings.demo_mode:
        return None
    return OllamaMedGemmaClient(
        settings,
        model=settings.ollama_radiology_model,
        timeout=settings.medgemma_vision_timeout_seconds,
    )
