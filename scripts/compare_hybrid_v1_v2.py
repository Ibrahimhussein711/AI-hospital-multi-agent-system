
from pathlib import Path

from medical_rag.vector_store import get_qdrant_client

from medical_rag.hybrid_store import (
    HYBRID_COLLECTION_NAME,
    HYBRID_V2_COLLECTION_NAME,
)

from medical_rag.hybrid_retriever import (
    search_hybrid_medical_evidence,
)


# ============================================================
# Benchmark Configuration
# ============================================================

TOP_K = 3
CANDIDATE_LIMIT = 40
CLINICAL_ONLY = True

REPORT_PATH = Path(
    "reports/hybrid_v1_v2_comparison.md"
)

COLLECTIONS = {
    "V1 - Original Chunking": HYBRID_COLLECTION_NAME,
    "V2 - Structure-Aware Chunking": HYBRID_V2_COLLECTION_NAME,
}

QUESTIONS = [
    (
        "What is the role of a 12-lead ECG in the "
        "initial evaluation of acute chest pain?"
    ),
    (
        "How should high-sensitivity cardiac troponin "
        "be used to evaluate acute chest pain?"
    ),
    (
        "What is the recommended management approach "
        "for low-risk patients with acute chest pain?"
    ),
    (
        "How should intermediate-risk patients with "
        "acute chest pain be evaluated?"
    ),
    (
        "When is coronary CT angiography appropriate "
        "for patients presenting with chest pain?"
    ),
]


# ============================================================
# Format Retrieved Evidence
# ============================================================

def format_evidence(evidence: dict) -> list[str]:
    """Format a retrieved chunk for manual evaluation."""

    text = " ".join(
        evidence["text"].split()
    )

    # Keep reports readable while retaining enough
    # source text to assess clinical relevance.
    preview = text[:450]

    if len(text) > 450:
        preview += "..."

    section_id = evidence.get("section_id") or "N/A"
    section_title = evidence.get("section_title") or "N/A"
    region = evidence.get("document_region") or "N/A"

    return [
        f"**Rank:** {evidence['rank']}",
        f"- Source: {evidence['source_id']}",
        f"- PDF page: {evidence['page']}",
        f"- Section ID: {section_id}",
        f"- Section title: {section_title}",
        f"- Document region: {region}",
        f"- Content type: {evidence.get('content_type', 'N/A')}",
        f"- Chunk ID: `{evidence['chunk_id']}`",
        "",
        f"> {preview}",
        "",
    ]


# ============================================================
# Run V1 vs V2 Comparison
# ============================================================

def main() -> None:

    client = get_qdrant_client()

    report = [
        "# Medical Hybrid Retrieval: V1 vs V2",
        "",
        "## Evaluation Settings",
        "",
        f"- Top K: {TOP_K}",
        f"- Candidate limit: {CANDIDATE_LIMIT}",
        f"- Clinical only: {CLINICAL_ONLY}",
        "- Retrieval method: Dense + BM25 + RRF",
        "",
        "Note: Fusion scores are not directly comparable "
        "between collections and are not clinical "
        "confidence scores.",
        "",
    ]

    try:

        # Verify both databases are available.
        for collection_name in COLLECTIONS.values():

            if not client.collection_exists(
                collection_name
            ):
                raise RuntimeError(
                    f"Missing collection: {collection_name}"
                )

        for number, question in enumerate(
            QUESTIONS,
            start=1,
        ):

            print(
                f"Evaluating question {number}/{len(QUESTIONS)}...",
                flush=True,
            )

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
                    f"Retrieved results: {len(results)}",
                    "",
                ])

                if not results:
                    report.extend([
                        "No results found.",
                        "",
                    ])
                    continue

                for evidence in results:

                    report.extend(
                        format_evidence(evidence)
                    )

        # Save readable benchmark report.
        REPORT_PATH.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        REPORT_PATH.write_text(
            "\n".join(report),
            encoding="utf-8",
        )

        print()
        print("=== COMPARISON COMPLETE ===")
        print(f"Questions evaluated: {len(QUESTIONS)}")
        print(f"Results per collection: top {TOP_K}")
        print(f"Clinical filtering: {CLINICAL_ONLY}")
        print(f"Report saved: {REPORT_PATH}")

    finally:
        client.close()


if __name__ == "__main__":
    main()
