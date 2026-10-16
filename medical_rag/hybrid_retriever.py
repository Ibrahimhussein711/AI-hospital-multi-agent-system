import math

from qdrant_client import QdrantClient, models

from medical_rag.embedder import embed_query
from medical_rag.sparse_embedder import sparse_embed_query
from medical_rag.hybrid_store import (
    HYBRID_COLLECTION_NAME,
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
)


REQUIRED_EVIDENCE_FIELDS = (
    "chunk_id",
    "text",
    "source_id",
    "source",
    "source_url",
    "page",
)


def search_hybrid_medical_evidence(
    query: str,
    client: QdrantClient,
    top_k: int = 5,
    candidate_limit: int = 40,
    collection_name: str = HYBRID_COLLECTION_NAME,
) -> list[dict]:
    """
    Retrieve medical evidence using Dense + BM25 + RRF.

    Preserve citations and distinguish RRF fusion scores
    from dense-vector similarity scores.
    """

    if not isinstance(query, str) or not query.strip():
        raise ValueError("Medical query must be non-empty")

    if (
        not isinstance(top_k, int)
        or isinstance(top_k, bool)
        or not 1 <= top_k <= 50
    ):
        raise ValueError("top_k must be between 1 and 50")

    if (
        not isinstance(candidate_limit, int)
        or isinstance(candidate_limit, bool)
        or candidate_limit < top_k
    ):
        raise ValueError(
            "candidate_limit must be an integer >= top_k"
        )

    if not client.collection_exists(collection_name):
        raise ValueError(
            f"Hybrid collection not found: {collection_name}"
        )

    query = query.strip()

    dense_vector = embed_query(query)
    sparse_vector = sparse_embed_query(query)

    if not sparse_vector["indices"]:
        raise ValueError(
            "Query has no searchable BM25 terms"
        )

    response = client.query_points(
        collection_name=collection_name,
        prefetch=[
            models.Prefetch(
                query=dense_vector,
                using=DENSE_VECTOR_NAME,
                limit=candidate_limit,
            ),
            models.Prefetch(
                query=models.SparseVector(
                    indices=sparse_vector["indices"],
                    values=sparse_vector["values"],
                ),
                using=SPARSE_VECTOR_NAME,
                limit=candidate_limit,
            ),
        ],
        query=models.FusionQuery(
            fusion=models.Fusion.RRF,
        ),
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

        page = payload["page"]

        if (
            not isinstance(page, int)
            or isinstance(page, bool)
            or page < 1
        ):
            raise ValueError("Invalid evidence page number")

        score = float(hit.score)

        if not math.isfinite(score):
            raise ValueError("Invalid fusion score")

        evidence.append({
            **payload,
            "point_id": str(hit.id),
            "rank": rank,
            "fusion_score": score,
            "retrieval_method": "hybrid_rrf",
        })

    return evidence