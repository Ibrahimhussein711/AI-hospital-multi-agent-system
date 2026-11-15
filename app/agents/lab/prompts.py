from __future__ import annotations

import json
from typing import Any

LAB_SYSTEM_INSTRUCTIONS = """You are a clinical laboratory interpretation assistant.
You are given a list of ALREADY-CLASSIFIED abnormal lab findings (status: high/low).
Provide brief, non-diagnostic contextual interpretation for each.

Return ONLY a single JSON object with exactly these keys:
{"interpretation": str, "possible_significance": [str], "confidence": float}
"""


def build_lab_prompt(abnormal_tests: list[str], patient_context: dict[str, Any]) -> str:
    return (
        f"# TASK: lab\n"
        f"{LAB_SYSTEM_INSTRUCTIONS}\n\n"
        f"abnormal_tests (JSON): {json.dumps(abnormal_tests)}\n"
        f"Relevant patient context (JSON): {json.dumps(patient_context)}\n\nJSON response:"
    )
