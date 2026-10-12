"""Ollama client helpers for MedGemma text and image prompts."""

from pathlib import Path
from typing import Any

import httpx
import ollama

from config import get_settings


class MedGemmaUnavailableError(RuntimeError):
    """Raised when the configured Ollama model cannot be reached or loaded."""


def generate_response(
    prompt: str,
    image_path: str | Path | None = None,
    model: str | None = None,
    *,
    image_bytes: bytes | None = None,
) -> str:
    """Generate a MedGemma response, optionally grounded in one image."""
    if image_path is not None and image_bytes is not None:
        raise ValueError("Provide either image_path or image_bytes, not both.")

    settings = get_settings()
    model = model or settings.DEFAULT_MODEL
    message: dict[str, Any] = {"role": "user", "content": prompt}

    if image_path is not None:
        image = Path(image_path)
        if not image.is_file():
            raise FileNotFoundError(f"Image file not found: {image}")
        message["images"] = [image.read_bytes()]
    elif image_bytes is not None:
        message["images"] = [image_bytes]

    client = ollama.Client(host=settings.OLLAMA_HOST)

    try:
        response = client.chat(model=model, messages=[message])
    except ollama.ResponseError as exc:
        if exc.status_code == 404:
            raise MedGemmaUnavailableError(
                f"Ollama model '{model}' is unavailable. "
                f"Run `ollama pull {model}` and try again."
            ) from exc
        raise RuntimeError(
            f"Ollama returned an error (HTTP {exc.status_code}): {exc.error}"
        ) from exc
    except httpx.HTTPError as exc:
        raise MedGemmaUnavailableError(
            f"Could not connect to Ollama at {settings.OLLAMA_HOST}. "
            "Start Ollama and try again."
        ) from exc

    content = response.message.content
    if not content:
        raise ValueError("Ollama returned an empty response.")
    return content