from medical_rag.vector_store import get_qdrant_client
from medical_rag.hybrid_retriever import (
    search_hybrid_medical_evidence,
)


QUERIES = [
    "What is the recommended initial evaluation for acute chest pain?",
    "When should a 12-lead ECG be obtained in acute chest pain?",
    "What is the role of high-sensitivity cardiac troponin in suspected ACS?",
    "How should chest pain be assessed in women?",
    "How should low-risk patients with acute chest pain be evaluated?",
]


def main():
    client = get_qdrant_client()

    try:
        for number, query in enumerate(QUERIES, start=1):
            print("\n" + "=" * 70)
            print(f"QUESTION {number}: {query}")
            print("=" * 70)

            for mode, clinical_only in [
                ("HYBRID ALL", False),
                ("HYBRID CLINICAL ONLY", True),
            ]:
                results = search_hybrid_medical_evidence(
                    query,
                    client,
                    top_k=3,
                    clinical_only=clinical_only,
                )

                print(f"\n{mode}")

                for result in results:
                    text = " ".join(result["text"].split())

                    print(
                        f"Rank {result['rank']} | "
                        f"Page {result['page']} | "
                        f"Type: {result.get('content_type')}"
                    )
                    print(f"Text: {text[:180]}")

    finally:
        client.close()


if __name__ == "__main__":
    main()