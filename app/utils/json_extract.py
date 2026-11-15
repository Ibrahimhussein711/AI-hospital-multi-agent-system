from __future__ import annotations

import json
import re
from typing import Any


def extract_json(raw: str) -> dict[str, Any]:
    """Best-effort extraction of a JSON object from raw model output.

    Handles the common cases of markdown code fences and leading/trailing
    prose around the JSON payload. Raises ValueError if no object is found
    or it isn't valid JSON — callers turn this into a MALFORMED_MODEL_OUTPUT
    AgentError rather than propagating an exception.
    """
    text = raw.strip()
    text = re.sub(r"^```(json)?", "", text, flags=re.IGNORECASE).strip()
    text = re.sub(r"```$", "", text).strip()
    match = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not match:
        raise ValueError("No JSON object found in model output")
    return json.loads(match.group(0))
