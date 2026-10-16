from medical_rag.vector_store import get_qdrant_client
from medical_rag.retriever import search_medical_evidence
from medical_rag.hybrid_retriever import (
    search_hybrid_medical_evidence,
)


MEDICAL_QUERIES = [
    "What is the recommended initial evaluation for acute chest pain?",
    "When should a 12-lead ECG be obtained in acute chest pain?",
    "What is the role of high-sensitivity cardiac troponin in suspected ACS?",
    "How should chest pain be assessed in women?",
    "How should low-risk patients with acute chest pain be evaluated?",
]


def display_results(method, results, score_field):
    print(f"\n{method} RESULTS")

    for result in results:
        text = " ".join(result["text"].split())

        print(
            f"Rank {result['rank']} | "
            f"PDF Page {result['page']} | "
            f"Score {result[score_field]:.4f}"
        )
        print(f"Source: {result['source_id']}")
        print(f"Text: {text[:220]}")
        print("-" * 60)


def main():
    client = get_qdrant_client()

    try:
        for number, query in enumerate(
            MEDICAL_QUERIES, start=1
        ):
            print("\n" + "=" * 70)
            print(f"MEDICAL QUESTION {number}")
            print(query)
            print("=" * 70)

            dense_results = search_medical_evidence(
                query,
                client,
                top_k=3,
            )

            hybrid_results = search_hybrid_medical_evidence(
                query,
                client,
                top_k=3,
            )

            display_results(
                "DENSE",
                dense_results,
                "relevance_score",
            )

            display_results(
                "HYBRID",
                hybrid_results,
                "fusion_score",
            )

    finally:
        client.close()


if __name__ == "__main__":
    main()