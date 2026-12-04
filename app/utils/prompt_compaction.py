"""Shrink structured context before it is sent to an LLM.

A single case used to send ~17k tokens to Groq (full deterministic-score
objects with citations and narratives, full retrieved passages with all
provenance metadata, pretty-printed JSON), which exceeds the Groq free-tier
limit of 8k tokens/minute and caused long retry waits or failed agents.
The deterministic results themselves are unchanged; only the copy sent to the
model is trimmed. Full objects still go to the UI and the SBAR builder.
"""

from __future__ import annotations

from typing import Any

# Verbose explanatory fields the model does not need to reason over: they are
# fixed text attached to every score and are already shown in the UI/SBAR.
_SCORE_DROP_KEYS = {
    "guideline_citation",
    "clinical_warning",
    "clinical_narrative",
    "clinical_guidance",
    "clinical_recommendation",
    "clinical_management",
    "diagnostic_strategy",
    "interpretation",
    "recommendation",
    "adverse_outcome_risk",
    "hemodynamic_status",
    "items_breakdown",
    "components",
    "failed_criteria",
    "governance_directive",
}

_DOC_META_KEEP = ("doc_id", "issuing_organization", "guideline_version", "condition", "section")


def compact_scores(scores: dict[str, Any] | None) -> dict[str, Any]:
    if not scores:
        return {}
    out: dict[str, Any] = {}
    for name, value in scores.items():
        if isinstance(value, dict):
            out[name] = {k: v for k, v in value.items() if k not in _SCORE_DROP_KEYS}
        else:
            out[name] = value
    return out


def compact_eval_result(eval_result: dict[str, Any] | None) -> dict[str, Any] | None:
    if not eval_result:
        return eval_result
    out = dict(eval_result)
    if "deterministic_scores" in out:
        out["deterministic_scores"] = compact_scores(out["deterministic_scores"])
    return out


def compact_reasoning(reasoning: dict[str, Any] | None) -> dict[str, Any] | None:
    """Clinical-reasoning output without the bulky deterministic sub-objects."""
    if not reasoning:
        return reasoning
    out = {k: v for k, v in reasoning.items() if k not in ("age_boundary_check",)}
    if "deterministic_scores" in out:
        out["deterministic_scores"] = compact_scores(out["deterministic_scores"])
    return out


def compact_documents(documents: list[dict[str, Any]] | None, max_chars: int = 500) -> list[dict[str, Any]]:
    compacted = []
    for doc in documents or []:
        if not isinstance(doc, dict):
            continue
        meta = doc.get("metadata") or {}
        text = doc.get("text") or ""
        if len(text) > max_chars:
            text = text[:max_chars].rstrip() + "…"
        item = {"source": doc.get("source"), "score": doc.get("score"), "text": text}
        item.update({k: meta[k] for k in _DOC_META_KEEP if meta.get(k)})
        compacted.append(item)
    return compacted
