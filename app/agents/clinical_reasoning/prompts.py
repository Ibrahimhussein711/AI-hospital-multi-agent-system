from __future__ import annotations

import json
from typing import Any

REASONING_SYSTEM_INSTRUCTIONS = """You are a clinical reasoning support assistant.
Combine the triage, laboratory, and radiology results below into a structured synthesis.

Rules:
- Identify findings that are consistent across sources.
- Identify any conflicting information between sources.
- Identify important information that is still missing.
- Do NOT state a definitive diagnosis; frame everything as decision support.
- Do NOT invent findings that are not present in the inputs.

Return ONLY a single JSON object with exactly these keys:
{"key_findings": [str], "supporting_evidence": [str], "conflicting_information": [str],
 "missing_information": [str], "clinical_reasoning": str, "confidence": float}
"""


def build_reasoning_prompt(patient_data: dict[str, Any], triage_result: dict[str, Any] | None,
                            lab_result: dict[str, Any] | None, radiology_result: dict[str, Any] | None) -> str:
    context = {
        "patient_data": patient_data,
        "triage_result": triage_result,
        "lab_result": lab_result,
        "radiology_result": radiology_result,
    }
    return (
        f"# TASK: reasoning\n"
        f"{REASONING_SYSTEM_INSTRUCTIONS}\n\nContext (JSON):\n{json.dumps(context, indent=2)}\n\nJSON response:"
    )
