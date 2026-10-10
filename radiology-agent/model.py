"""Ollama client helpers for MedGemma text and image prompts."""

from pathlib import Path
from typing import Any

import ollama

from config import get_settings


def generate_response(
    prompt: str,
    image_path: str | Path | None = None,
    model: str | None = None,
) -> str:
    """Generate a MedGemma response, optionally grounded in one image."""
    settings = get_settings()
    model = model or settings.DEFAULT_MODEL
    message: dict[str, Any] = {"role": "user", "content": prompt}

    if image_path is not None:
        image = Path(image_path)
        if not image.is_file():
            raise FileNotFoundError(f"Image file not found: {image}")
        message["images"] = [image.read_bytes()]

    client = ollama.Client(host=settings.OLLAMA_HOST)

    try:
        response = client.chat(model=model, messages=[message])
    except ConnectionError as exc:
        raise RuntimeError(
            f"Could not connect to Ollama at {settings.OLLAMA_HOST}. "
            "Start Ollama and try again."
        ) from exc
    except ollama.ResponseError as exc:
        if exc.status_code == 404:
            raise RuntimeError(
                f"Ollama model '{model}' is unavailable. "
                f"Run `ollama list` to see the exact name, or: ollama pull {model}"
            ) from exc
        raise

    return response.message.content