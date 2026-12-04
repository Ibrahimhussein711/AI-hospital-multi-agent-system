from __future__ import annotations

import json
from typing import Any

from app.utils.prompt_compaction import compact_eval_result

REASONING_SYSTEM_INSTRUCTIONS = """You are a clinical reasoning support assistant.
Combine the triage, laboratory, radiology results, and deterministic clinical evaluations below into a structured synthesis.

Rules:
- Identify findings that are consistent across sources.
- Differentiate clinical discordance (e.g. normal chest X-ray in acute pulmonary embolism) from true factual contradictions.
- Review deterministic clinical risk scores (HEART, Wells PE, PERC, YEARS, qSOFA, SIRS, NEWS2, Sepsis-3). Do NOT recalculate or invent scores.
- Note that qSOFA >= 2 is an adverse outcome indicator, NOT a definitive diagnosis of sepsis.
- Identify pathway-conditional missing clinical data.
- Do NOT state a definitive diagnosis; frame everything as decision support.
- Do NOT invent findings that are not present in the inputs.

Return ONLY a single JSON object with exactly these keys:
{"key_findings": [str], "supporting_evidence": [str], "conflicting_information": [str],
 "missing_information": [str], "clinical_reasoning": str, "confidence": float}
"""


def build_reasoning_prompt(
    patient_data: dict[str, Any],
    triage_result: dict[str, Any] | None,
    lab_result: dict[str, Any] | None,
    radiology_result: dict[str, Any] | None,
    eval_result: dict[str, Any] | None = None,
) -> str:
    context = {
        "patient_data": patient_data,
        "triage_result": triage_result,
        "lab_result": lab_result,
        "radiology_result": radiology_result,
        "deterministic_clinical_eval": compact_eval_result(eval_result),
    }
    return (
        f"# TASK: reasoning\n"
        f"{REASONING_SYSTEM_INSTRUCTIONS}\n\nContext (JSON):\n{json.dumps(context)}\n\nJSON response:"
    )
