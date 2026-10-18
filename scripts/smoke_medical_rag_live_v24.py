"""Live, read-only smoke test: Qdrant Hybrid V2.4 -> MedCPT -> Evidence Guard.

Run from the repository root (inside the active virtual environment):
    python -m scripts.smoke_medical_rag_live_v24
    python -m scripts.smoke_medical_rag_live_v24 --case Q14

This does NOT change the production retriever, coordinator, or Qdrant collection.
Guard decisions are heuristic context checks, NOT clinical validation.
"""
from __future__ import annotations

import argparse
import time
from typing import Callable

CASES = {
    "Q05": "When is coronary CT angiography appropriate for patients presenting with chest pain?",
    "Q12": "How are intermediate-risk patients with acute chest pain and no known coronary artery disease evaluated?",
    "Q14": "What is the recommended invasive evaluation for high-risk patients presenting with acute chest pain?",
    "Q20": "How does coronary CT angiography for coronary artery disease differ from CT angiography used for suspected aortic dissection?",
}
DEFAULT_CASES = ("Q12", "Q14", "Q20")
CANDIDATE_COUNT = 20
PREFETCH_LIMIT = 40
FINAL_TOP_K = 3
REQUIRED_METADATA = ("chunk_id", "text", "source_id", "source", "source_url", "page")


def run_case(
    question_id: str,
    query: str,
    *,
    client: object,
    collection_name: str,
    retriever: Callable,
    reranker: Callable,
    evidence_guard: Callable,
) -> dict:
    """Run a single live case with injectable dependencies for offline unit tests."""
    t0 = time.perf_counter()
    candidates = retriever(
        query=query,
        client=client,
        top_k=CANDIDATE_COUNT,
        candidate_limit=PREFETCH_LIMIT,
        collection_name=collection_name,
        clinical_only=True,
    )
    retrieval_seconds = time.perf_counter() - t0
    if not isinstance(candidates, list) or not candidates:
        raise RuntimeError(f"{question_id}: Hybrid retriever returned no candidate list")
    if len(candidates) > CANDIDATE_COUNT:
        raise RuntimeError(f"{question_id}: retriever returned more than 20 candidates")
    if len({item.get('chunk_id') for item in candidates if isinstance(item, dict)}) != len(candidates):
        raise RuntimeError(f"{question_id}: duplicate or malformed retrieved candidates")
    for index, item in enumerate(candidates, 1):
        if not isinstance(item, dict) or any(not item.get(k) for k in REQUIRED_METADATA):
            raise RuntimeError(f"{question_id}: missing source/citation metadata in candidate {index}")
        if not isinstance(item['page'], int) or isinstance(item['page'], bool) or item['page'] < 1:
            raise RuntimeError(f"{question_id}: invalid source page in candidate {index}")

    # CRITICAL: return ALL candidates in MedCPT order, not merely top three.
    # The guard needs later candidates to replace rejected ones.
    t1 = time.perf_counter()
    ranked = reranker(query=query, evidence=candidates, top_k=len(candidates))
    rerank_seconds = time.perf_counter() - t1
    if not isinstance(ranked, list) or len(ranked) != len(candidates):
        raise RuntimeError(f"{question_id}: MedCPT did not return the entire candidate pool")
    if {x['chunk_id'] for x in ranked} != {x['chunk_id'] for x in candidates}:
        raise RuntimeError(f"{question_id}: MedCPT changed candidate identity")

    t2 = time.perf_counter()
    guarded = evidence_guard(query=query, ranked_evidence=ranked, top_k=FINAL_TOP_K)
    guard_seconds = time.perf_counter() - t2
    if not isinstance(guarded, dict) or not isinstance(guarded.get('evidence'), list):
        raise RuntimeError(f"{question_id}: invalid Evidence Guard result")
    final = guarded['evidence']
    if len(final) > FINAL_TOP_K:
        raise RuntimeError(f"{question_id}: Evidence Guard returned too many results")
    if not all(item.get('chunk_id') in {x['chunk_id'] for x in ranked} for item in final):
        raise RuntimeError(f"{question_id}: guard invented an evidence chunk")
    if any(item.get('reranker_model') != 'ncbi/MedCPT-Cross-Encoder' for item in final):
        raise RuntimeError(f"{question_id}: unexpected reranker model in evidence")
    if guarded.get('clinical_validation') != 'NOT_PERFORMED':
        raise RuntimeError(f"{question_id}: unexpected clinical validation flag")

    return {
        'question_id': question_id,
        'query': query,
        'collection_name': collection_name,
        'candidate_count': len(candidates),
        'medcpt_ranked_count': len(ranked),
        'medcpt_top3': ranked[:FINAL_TOP_K],
        'guarded_top3': final,
        'guard_status': guarded.get('status'),
        'rejected': guarded.get('rejected', []),
        'warnings': guarded.get('warnings', []),
        'coverage': guarded.get('coverage', {}),
        'seconds': {
            'hybrid': retrieval_seconds,
            'medcpt': rerank_seconds,
            'guard': guard_seconds,
        },
    }


def _format_evidence(item: dict) -> str:
    score = item.get('rerank_score')
    score_label = f'{score:.3f}' if isinstance(score, (float, int)) else 'N/A'
    return (
        f"p.{item.get('page')} | section={item.get('section_id') or 'N/A'} "
        f"| hybrid_rank={item.get('retrieval_rank', 'N/A')} "
        f"| medcpt_rank={item.get('rerank_rank', item.get('rank'))} "
        f"| medcpt_score={score_label}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--case', choices=tuple(CASES), action='append',
        help='Select a case; repeat to test several (default: Q12 Q14 Q20)',
    )
    args = parser.parse_args()

    from medical_rag.vector_store import get_qdrant_client
    from medical_rag.hybrid_store import HYBRID_V24_COLLECTION_NAME
    from medical_rag.hybrid_retriever import search_hybrid_medical_evidence
    from medical_rag.medcpt_reranker import rerank_medical_evidence_medcpt
    from medical_rag.evidence_guard import select_context_consistent_evidence

    ids = tuple(dict.fromkeys(args.case or DEFAULT_CASES))
    client = get_qdrant_client()
    results = []
    try:
        if not client.collection_exists(HYBRID_V24_COLLECTION_NAME):
            raise RuntimeError(f'Missing V2.4 collection: {HYBRID_V24_COLLECTION_NAME}')
        print('=== MEDICAL RAG V2.4 LIVE SMOKE TEST ===', flush=True)
        print('Collection:', HYBRID_V24_COLLECTION_NAME, flush=True)
        print('Pipeline: Hybrid(20, clinical_only) -> MedCPT(all 20) -> Evidence Guard(top 3)', flush=True)
        print('Cases:', ', '.join(ids), flush=True)
        print('Read-only: no Qdrant writes, no coordinator modifications.\n', flush=True)

        for qid in ids:
            print(f'Running {qid} ...', flush=True)
            result = run_case(
                qid, CASES[qid], client=client,
                collection_name=HYBRID_V24_COLLECTION_NAME,
                retriever=search_hybrid_medical_evidence,
                reranker=rerank_medical_evidence_medcpt,
                evidence_guard=select_context_consistent_evidence,
            )
            results.append(result)
            timings = result['seconds']
            print(
                f"{qid}: candidates={result['candidate_count']} "
                f"| MedCPT ranked={result['medcpt_ranked_count']} "
                f"| accepted top3={len(result['guarded_top3'])} "
                f"| status={result['guard_status']}", flush=True,
            )
            print(
                f"  timings: hybrid={timings['hybrid']:.2f}s "
                f"| MedCPT={timings['medcpt']:.2f}s "
                f"| Guard={timings['guard']:.3f}s", flush=True,
            )
            print('  BEFORE (MedCPT top 3):', flush=True)
            for item in result['medcpt_top3']:
                print('   ', _format_evidence(item), flush=True)
            print('  AFTER (Guard top 3):', flush=True)
            for item in result['guarded_top3']:
                print('   ', _format_evidence(item), flush=True)
            if result['rejected']:
                print('  rejected context candidates:', len(result['rejected']), flush=True)
                for item in result['rejected'][:5]:
                    print('   ', item['reason'], f"page={item['page']}", flush=True)
            if result['coverage']:
                print('  comparative CTA coverage:', result['coverage'], flush=True)
            if result['warnings']:
                print('  WARNINGS:', ' | '.join(result['warnings']), flush=True)
            print('', flush=True)
    finally:
        client.close()

    if any(row['guard_status'] == 'insufficient' for row in results):
        print('INCOMPLETE: one or more queries had no context-consistent evidence.')
        raise SystemExit(2)
    print('PASS: Technical live smoke test completed. NOT clinically validated.')
    print('Next: separate review of evidence quality, fallback behavior, and coordinator API.')


if __name__ == '__main__':
    main()
