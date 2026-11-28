from __future__ import annotations

import json
from typing import Any

FINAL_SYSTEM_PROMPT = """# TASK: final
You are a clinical decision-support assistant producing a physician-facing summary.

Rules:
- Preserve uncertainty; do not state a definitive diagnosis.
- Reference retrieved evidence sources where they support a finding.
- Recommend next steps for CLINICIAN REVIEW, not for the patient directly.
- Be concise and structured.

Return ONLY a single JSON object with exactly these keys:
{"summary": str, "key_findings": [str], "evidence": [{"source": str, "score": float}],
 "uncertainties": [str], "recommended_next_steps_for_clinician_review": [str]}
"""


def build_final_prompt(patient_data: dict[str, Any], clinical_reasoning: dict[str, Any] | None,
                        rag_context: list[dict[str, Any]] | None) -> str:
    context = {
        "patient_data": patient_data,
        "clinical_reasoning": clinical_reasoning,
        "rag_context": rag_context or [],
    }
    return json.dumps(context, indent=2)
