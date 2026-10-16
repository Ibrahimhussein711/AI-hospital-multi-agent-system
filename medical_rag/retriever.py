from qdrant_client import QdrantClient

from medical_rag.embedder import embed_query
from medical_rag.vector_store import COLLECTION_NAME


REQUIRED_EVIDENCE_FIELDS = (
    "chunk_id",
    "text",
    "source_id",
    "source",
    "source_url",
    "page",
)


def search_medical_evidence(
    query: str,
    client: QdrantClient,
    top_k: int = 5,
    collection_name: str = COLLECTION_NAME,
) -> list[dict]:
    """
    Retrieve relevant medical evidence from Qdrant.

    Return source-grounded passages with citation metadata.
    Similarity scores measure relevance, not clinical certainty.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Medical search query must be non-empty")

    if (
        not isinstance(top_k, int)
        or isinstance(top_k, bool)
        or not 1 <= top_k <= 50
    ):
        raise ValueError("top_k must be between 1 and 50")

    if not client.collection_exists(collection_name):
        raise ValueError(
            f"Medical collection not found: {collection_name}. "
            "Build the medical index before searching."
        )

    query_vector = embed_query(query.strip())

    response = client.query_points(
        collection_name=collection_name,
        query=query_vector,
        limit=top_k,
        with_payload=True,
        with_vectors=False,
    )

    evidence = []

    for rank, hit in enumerate(response.points, start=1):
        payload = hit.payload or {}

        missing = [
            field
            for field in REQUIRED_EVIDENCE_FIELDS
            if field not in payload
            or payload[field] is None
            or payload[field] == ""
        ]

        if missing:
            raise ValueError(
                f"Medical evidence missing metadata: {missing}"
            )

        evidence.append({
            **payload,
            "point_id": str(hit.id),
            "rank": rank,
            "relevance_score": float(hit.score),
        })

    return evidence