"""Step 232: read-only live integration smoke test, including injected failures.

Run from the repository root with the local Qdrant collection present:
    python -m scripts.smoke_medical_rag_fallback_live_v24

Real MedCPT is called ONCE; two additional checks inject synthetic failures.
No Qdrant writes, no Coordinator changes, no claims of clinical validation.
"""
from __future__ import annotations

from medical_rag.pipeline_v24 import (
    PipelineSafetyError,
    retrieve_medical_evidence_v24,
    run_pipeline_with_dependencies,
)

QUERY = "What is the recommended invasive evaluation for high-risk patients presenting with acute chest pain?"
MODEL = "ncbi/MedCPT-Cross-Encoder"


def verify_result(result: dict, *, expected_mode: str, top_k: int = 3) -> None:
    assert isinstance(result, dict), "Pipeline did not return a dictionary"
    assert result.get("mode") == expected_mode, f"Unexpected mode: {result.get('mode')}"
    assert result.get("degraded") is (expected_mode == "hybrid_fallback")
    assert result.get("clinical_validation") == "NOT_PERFORMED"
    assert result.get("medical_answer_authorized") is False
    assert result.get("requires_clinical_review") is True
    assert result.get("status") in {"candidate_set", "partial", "insufficient"}
    assert result.get("candidate_count", 0) > 0
    evidence = result.get("evidence")
    assert isinstance(evidence, list) and 0 < len(evidence) <= top_k
    ids = set()
    for i, item in enumerate(evidence, 1):
        assert item.get("rank") == i, "Guard failed to produce sequential final ranks"
        for field in ("text", "source", "source_id", "source_url", "chunk_id"):
            assert isinstance(item.get(field), str) and item[field].strip(), f"Missing {field}"
        assert isinstance(item.get("page"), int) and item["page"] > 0
        assert item["chunk_id"] not in ids, "Duplicate selected evidence"
        ids.add(item["chunk_id"])
        if expected_mode == "medcpt":
            assert item.get("reranker_model") == MODEL
            assert isinstance(item.get("rerank_score"), (int, float))
        else:
            assert item.get("reranker_model") is None
            assert item.get("rerank_score") is None
    assert not any(str(x.get("section_id") or "").startswith("4.1.2") for x in evidence), (
        "High-risk question received an intermediate-risk section"
    )
    warnings = result.get("warnings", [])
    assert isinstance(warnings, list)
    if expected_mode == "hybrid_fallback":
        assert any(w.startswith("medcpt_unavailable:") for w in warnings), (
            "Missing explicit degraded-mode warning"
        )


def print_result(label: str, result: dict) -> None:
    print(f"\n=== {label} ===", flush=True)
    print(
        f"mode={result['mode']} | degraded={result['degraded']} "
        f"| status={result['status']} | candidates={result['candidate_count']} "
        f"| evidence={len(result['evidence'])}", flush=True,
    )
    print("warnings:", result.get("warnings", []), flush=True)
    for row in result["evidence"]:
        print(
            f"  final_rank={row['rank']} | p.{row['page']} "
            f"| section={row.get('section_id') or 'N/A'} "
            f"| original_hybrid_rank={row.get('retrieval_rank', 'N/A')}",
            flush=True,
        )
    print("medical_answer_authorized:", result["medical_answer_authorized"], flush=True)


def main() -> None:
    from medical_rag.vector_store import get_qdrant_client
    from medical_rag.hybrid_store import HYBRID_V24_COLLECTION_NAME
    from medical_rag.hybrid_retriever import search_hybrid_medical_evidence
    from medical_rag.evidence_guard import select_context_consistent_evidence

    client = get_qdrant_client()
    try:
        if not client.collection_exists(HYBRID_V24_COLLECTION_NAME):
            raise RuntimeError(f"Missing local V2.4 collection: {HYBRID_V24_COLLECTION_NAME}")
        print("=== STEP 232: LIVE NORMAL + FORCED FAILURE + FAIL-CLOSED ===", flush=True)
        print("Collection:", HYBRID_V24_COLLECTION_NAME, flush=True)
        print("Q14:", QUERY, flush=True)
        print("Qdrant access is read-only. Synthetic faults are NOT real model failures.", flush=True)

        # Case 1: real Qdrant Hybrid -> real MedCPT -> real guard.
        normal = retrieve_medical_evidence_v24(QUERY, client=client, top_k=3)
        verify_result(normal, expected_mode="medcpt")
        print_result("NORMAL: REAL MEDCPT", normal)

        # Case 2: same real Qdrant retrieval; injected model exception -> Hybrid fallback -> real guard.
        def simulated_model_failure(**_kwargs):
            raise RuntimeError("synthetic_test_failure")

        fallback = run_pipeline_with_dependencies(
            QUERY,
            client=client,
            collection_name=HYBRID_V24_COLLECTION_NAME,
            retriever=search_hybrid_medical_evidence,
            reranker=simulated_model_failure,
            evidence_guard=select_context_consistent_evidence,
            top_k=3,
        )
        verify_result(fallback, expected_mode="hybrid_fallback")
        print_result("FORCED MEDCPT FAILURE: GUARDED HYBRID FALLBACK", fallback)

        # Case 3: injected model failure AND injected guard failure; should fail closed.
        def simulated_guard_failure(**_kwargs):
            raise RuntimeError("synthetic_guard_failure")

        try:
            run_pipeline_with_dependencies(
                QUERY,
                client=client,
                collection_name=HYBRID_V24_COLLECTION_NAME,
                retriever=search_hybrid_medical_evidence,
                reranker=simulated_model_failure,
                evidence_guard=simulated_guard_failure,
                top_k=3,
            )
        except PipelineSafetyError as exc:
            assert "Evidence Guard failed" in str(exc), "Wrong fail-closed error"
            print("\n=== FORCED GUARD FAILURE ===", flush=True)
            print("PASS: PipelineSafetyError raised; no evidence was released.", flush=True)
        else:
            raise AssertionError("Safety issue: guard failure did NOT fail closed")

        print("\nPASS: Step 232 live normal/fallback/fail-closed checks completed.", flush=True)
        print("NOT clinically validated. No hard model timeout is implemented.", flush=True)
    finally:
        client.close()


if __name__ == "__main__":
    main()
