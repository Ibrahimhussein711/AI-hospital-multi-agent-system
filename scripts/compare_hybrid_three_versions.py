
from pathlib import Path

from medical_rag.vector_store import get_qdrant_client

from medical_rag.hybrid_store import (
    HYBRID_COLLECTION_NAME,
    HYBRID_V2_COLLECTION_NAME,
    HYBRID_V24_COLLECTION_NAME,
)

from medical_rag.hybrid_retriever import (
    search_hybrid_medical_evidence,
)

from scripts.compare_hybrid_v1_v2 import (
    QUESTIONS,
    TOP_K,
    CANDIDATE_LIMIT,
    CLINICAL_ONLY,
    format_evidence,
)


REPORT_PATH = Path(
    "reports/hybrid_three_versions_comparison.md"
)

COLLECTIONS = {
    "V1 - Original": HYBRID_COLLECTION_NAME,
    "V2 - Original Structure-Aware": HYBRID_V2_COLLECTION_NAME,
    "V2.4 - Improved TOC Detection": HYBRID_V24_COLLECTION_NAME,
}


def main():
    client = get_qdrant_client()

    report = [
        "# Medical Hybrid Retrieval: Three-Version Comparison",
        "",
        f"- Questions: {len(QUESTIONS)}",
        f"- Top K: {TOP_K}",
        f"- Candidate limit: {CANDIDATE_LIMIT}",
        f"- Clinical filtering: {CLINICAL_ONLY}",
        "- Retrieval: Dense + BM25 + RRF",
        "",
        "Fusion scores are not clinical confidence scores.",
        "",
    ]

    try:
        for name in COLLECTIONS.values():
            if not client.collection_exists(name):
                raise RuntimeError(
                    f"Missing collection: {name}"
                )

        for number, question in enumerate(
            QUESTIONS, start=1
        ):
            print(
                f"\nQuestion {number}/{len(QUESTIONS)}",
                flush=True,
            )
            print(question)

            report.extend([
                f"## Question {number}",
                "",
                f"**{question}**",
                "",
            ])

            for label, collection_name in COLLECTIONS.items():
                results = search_hybrid_medical_evidence(
                    query=question,
                    client=client,
                    top_k=TOP_K,
                    candidate_limit=CANDIDATE_LIMIT,
                    collection_name=collection_name,
                    clinical_only=CLINICAL_ONLY,
                )

                report.extend([
                    f"### {label}",
                    "",
                    f"Results: {len(results)}",
                    "",
                ])

                if results:
                    first = results[0]
                    preview = " ".join(
                        first["text"].split()
                    )[:110]

                    print(
                        f"  {label}: "
                        f"page {first['page']} | "
                        f"{first.get('content_type')} | "
                        f"{preview}"
                    )
                else:
                    print(f"  {label}: No results")

                for evidence in results:
                    report.extend(
                        format_evidence(evidence)
                    )

        REPORT_PATH.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        REPORT_PATH.write_text(
            "\n".join(report),
            encoding="utf-8",
        )

        print("\n=== COMPARISON COMPLETE ===")
        print("Questions:", len(QUESTIONS))
        print("Collections:", len(COLLECTIONS))
        print("Report:", REPORT_PATH)

    finally:
        client.close()


if __name__ == "__main__":
    main()
