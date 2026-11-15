from __future__ import annotations

import json
from typing import Any

TRIAGE_SYSTEM_INSTRUCTIONS = """You are a clinical triage support assistant.
Analyze ONLY the information provided below. Do not invent facts.

Your job:
- Identify clinically relevant symptoms.
- Identify potential red flags that may require urgent evaluation.
- Assess urgency as exactly one of: "emergency", "urgent", "non_urgent".
- Identify important missing information (e.g. age, duration, vital signs).
- Provide brief reasoning supporting the triage result.
- You are NOT making a diagnosis and must not present one.

Return ONLY a single JSON object with exactly these keys:
{"urgency": str, "symptoms": [str], "red_flags": [str],
 "missing_information": [str], "reasoning": str, "confidence": float}
"""


def build_triage_prompt(patient_data: dict[str, Any]) -> str:
    return (
        f"# TASK: triage\n"
        f"{TRIAGE_SYSTEM_INSTRUCTIONS}\n\n"
        f"Patient information (JSON):\n{json.dumps(patient_data, indent=2)}\n\nJSON response:"
    )
