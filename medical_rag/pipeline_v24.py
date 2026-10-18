"""Guarded medical-evidence retrieval for the 2021 chest-pain guideline.

V2.4 Hybrid(20, clinical_only=True) -> MedCPT(all 20) -> Evidence Guard(top_k).
If MedCPT raises or returns invalid candidates, use *guarded* Hybrid order.
If retrieval or guard fails, fail closed. NO clinical answer generation here.

This module does not write to Qdrant or change the Coordinator contracts.
It does not validate guideline currency, medical correctness, or entailment.
"""
from __future__ import annotations

import time
from typing import Any, Callable


REQUIRED = ("chunk_id", "text", "source_id", "source", "source_url", "page")
CANDIDATE_COUNT = 20
PREFETCH_LIMIT = 40


class PipelineSafetyError(RuntimeError):
    """A required evidence/provenance safety check failed; fail closed."""


def _validate_candidates(items: Any, *, label: str, max_len: int) -> None:
    if not isinstance(items, list) or len(items) > max_len:
        raise PipelineSafetyError(f"{label}: invalid candidate count/type")
    ids: set[str] = set()
    for i, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            raise PipelineSafetyError(f"{label}: candidate {i} is not a dictionary")
        for key in REQUIRED:
            value = item.get(key)
            if key == "page":
                if not isinstance(value, int) or isinstance(value, bool) or value < 1:
                    raise PipelineSafetyError(f"{label}: candidate {i} has invalid page")
            elif not isinstance(value, str) or not value.strip():
                raise PipelineSafetyError(f"{label}: candidate {i} missing {key}")
        if item["chunk_id"] in ids:
            raise PipelineSafetyError(f"{label}: duplicate chunk_id")
        ids.add(item["chunk_id"])


def _require_same_evidence(original: list[dict], changed: list[dict], *, label: str) -> None:
    _validate_candidates(changed, label=label, max_len=len(original))
    orig_map = {item["chunk_id"]: item for item in original}
    if set(orig_map) != {item["chunk_id"] for item in changed}:
        raise PipelineSafetyError(f"{label}: changed candidate set")
    for item in changed:
        original_item = orig_map[item["chunk_id"]]
        if any(item[key] != original_item[key] for key in REQUIRED):
            raise PipelineSafetyError(f"{label}: changed source, page or content")


def _as_hybrid_ranked(candidates: list[dict]) -> list[dict]:
    # Hybrid order is the original candidates list; never reuse MedCPT's scores.
    return [
        {
            **item,
            "retrieval_rank": item.get("rank", i),
            "rank": i,
            "rerank_score": None,
            "reranker_model": None,
            "ranking_method": "hybrid_rrf_fallback",
        }
        for i, item in enumerate(candidates, start=1)
    ]


def run_pipeline_with_dependencies(
    query: str,
    *,
    client: Any,
    collection_name: str,
    retriever: Callable[..., list[dict]],
    reranker: Callable[..., list[dict]],
    evidence_guard: Callable[..., dict],
    top_k: int = 3,
) -> dict:
    """Deterministic orchestration with injected dependencies for unit testing.

    ``status`` is *candidate availability*, not clinical validation.
    ``mode='hybrid_fallback'`` means MedCPT failed/returned invalid data;
    fallback evidence MUST pass the same guard. No silent unguarded bypass.
    """
    if not isinstance(query, str) or not query.strip():
        raise ValueError("query must be nonempty")
    if not isinstance(top_k, int) or isinstance(top_k, bool) or not 1 <= top_k <= 20:
        raise ValueError("top_k must be an integer in [1, 20]")
    if not isinstance(collection_name, str) or not collection_name.strip():
        raise ValueError("collection_name must be nonempty")

    t0 = time.perf_counter()
    # Retrieval failure is NOT MedCPT failure: never fabricate results.
    candidates = retriever(
        query=query,
        client=client,
        top_k=CANDIDATE_COUNT,
        candidate_limit=PREFETCH_LIMIT,
        collection_name=collection_name,
        clinical_only=True,
    )
    retrieval_seconds = time.perf_counter() - t0
    _validate_candidates(candidates, label="retriever", max_len=CANDIDATE_COUNT)

    mode = "medcpt"
    warnings: list[str] = []
    t1 = time.perf_counter()
    if not candidates:
        # Guard handles missing evidence; no reranker call needed.
        ranked = []
    else:
        try:
            ranked = reranker(query=query, evidence=candidates, top_k=len(candidates))
            _require_same_evidence(candidates, ranked, label="reranker")
            for i, item in enumerate(ranked, start=1):
                if item.get("reranker_model") != "ncbi/MedCPT-Cross-Encoder":
                    raise PipelineSafetyError("reranker: unexpected model identity")
                if item.get("rank") != i:
                    raise PipelineSafetyError("reranker: invalid result rank")
        except Exception as exc:
            # Includes model-load/inference failures and invalid model output.
            # Do not expose raw exception content in outward-facing warnings.
            mode = "hybrid_fallback"
            warnings.append(f"medcpt_unavailable:{type(exc).__name__}")
            ranked = _as_hybrid_ranked(candidates)
    rerank_seconds = time.perf_counter() - t1

    t2 = time.perf_counter()
    try:
        guarded = evidence_guard(query=query, ranked_evidence=ranked, top_k=top_k)
    except Exception as exc:
        # A failed safety guard is NOT permission to output raw evidence.
        raise PipelineSafetyError("Evidence Guard failed; no evidence released") from exc
    guard_seconds = time.perf_counter() - t2

    if not isinstance(guarded, dict) or not isinstance(guarded.get("evidence"), list):
        raise PipelineSafetyError("Evidence Guard returned an invalid response")
    if guarded.get("clinical_validation") != "NOT_PERFORMED":
        raise PipelineSafetyError("Evidence Guard returned an unexpected validation flag")
    selected = guarded["evidence"]
    if len(selected) > top_k:
        raise PipelineSafetyError("Evidence Guard returned too many chunks")
    _validate_candidates(selected, label="guard", max_len=top_k)
    orig_map = {item["chunk_id"]: item for item in candidates}
    for item in selected:
        original = orig_map.get(item["chunk_id"])
        if original is None or any(item[k] != original[k] for k in REQUIRED):
            raise PipelineSafetyError("Evidence Guard supplied an unknown or altered chunk")
    status = guarded.get("status")
    if status not in ("candidate_set", "partial", "insufficient"):
        raise PipelineSafetyError("Evidence Guard supplied an invalid status")
    if not selected and status != "insufficient":
        raise PipelineSafetyError("Empty evidence must have insufficient status")
    if selected and status == "insufficient":
        raise PipelineSafetyError("Insufficient status must contain no evidence")
    if len(selected) < top_k and status == "candidate_set":
        raise PipelineSafetyError("Incomplete candidate set mislabeled as complete")
    guard_warnings = guarded.get("warnings", [])
    if not isinstance(guard_warnings, list) or any(not isinstance(x, str) for x in guard_warnings):
        raise PipelineSafetyError("Evidence Guard supplied invalid warnings")
    warnings.extend(guard_warnings)
    coverage = guarded.get("coverage", {})
    if not isinstance(coverage, dict):
        raise PipelineSafetyError("Evidence Guard supplied invalid coverage")
    if coverage and not all(coverage.values()):
        warnings.append("incomplete_required_topic_coverage")

    return {
        "status": status,
        "mode": mode,
        "degraded": mode == "hybrid_fallback",
        "clinical_validation": "NOT_PERFORMED",
        "medical_answer_authorized": False,
        "requires_clinical_review": True,
        "query": query,
        "collection_name": collection_name,
        "candidate_count": len(candidates),
        "evidence": selected,
        "rejected": guarded.get("rejected", []),
        "warnings": warnings,
        "coverage": coverage,
        "timing_seconds": {
            "retrieval": retrieval_seconds,
            "reranking": rerank_seconds,
            "guard": guard_seconds,
        },
    }


def retrieve_medical_evidence_v24(query: str, *, client: Any, top_k: int = 3) -> dict:
    """Run real local Qdrant V2.4 + MedCPT + Guard. Client lifetime is caller-owned.

    Use with ``get_qdrant_client()``; do not write to Qdrant.
    Model exceptions fall back to *guarded* Hybrid, with ``degraded=True``.
    Does not implement a hard inference deadline or LLM answer generation.
    """
    from medical_rag.hybrid_store import HYBRID_V24_COLLECTION_NAME
    from medical_rag.hybrid_retriever import search_hybrid_medical_evidence
    from medical_rag.medcpt_reranker import rerank_medical_evidence_medcpt
    from medical_rag.evidence_guard import select_context_consistent_evidence

    return run_pipeline_with_dependencies(
        query,
        client=client,
        collection_name=HYBRID_V24_COLLECTION_NAME,
        retriever=search_hybrid_medical_evidence,
        reranker=rerank_medical_evidence_medcpt,
        evidence_guard=select_context_consistent_evidence,
        top_k=top_k,
    )
