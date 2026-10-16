import math

from qdrant_client import QdrantClient, models

from medical_rag.embedder import embed_query
from medical_rag.sparse_embedder import sparse_embed_query

from medical_rag.hybrid_store import (
    HYBRID_COLLECTION_NAME,
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
)


# ============================================================
# Medical Evidence Metadata
# ============================================================

REQUIRED_EVIDENCE_FIELDS = (
    "chunk_id",
    "text",
    "source_id",
    "source",
    "source_url",
    "page",
)


# ============================================================
# Clinical Content Types
# ============================================================

CLINICAL_CONTENT_TYPES = (
    "clinical_recommendation",
    "clinical_table",
    "clinical_discussion",
)


# ============================================================
# Medical Content Filtering
# ============================================================

def build_clinical_filter(
    clinical_only: bool = False,
) -> models.Filter | None:
    """
    Build an optional clinical-content filter.

    clinical_only=False:
        Search all indexed medical document chunks.

    clinical_only=True:
        Search only chunks classified as:
            - clinical_recommendation
            - clinical_table
            - clinical_discussion

    This filter does not delete or modify stored data.

    Content classifications are heuristic and must be
    evaluated before being used as the default search mode.
    """

    if not isinstance(clinical_only, bool):
        raise ValueError(
            "clinical_only must be a boolean"
        )

    if not clinical_only:
        return None

    return models.Filter(
        must=[
            models.FieldCondition(
                key="content_type",
                match=models.MatchAny(
                    any=list(CLINICAL_CONTENT_TYPES),
                ),
            )
        ]
    )


# ============================================================
# Hybrid Medical Evidence Retrieval
# ============================================================

def search_hybrid_medical_evidence(
    query: str,
    client: QdrantClient,
    top_k: int = 5,
    candidate_limit: int = 40,
    collection_name: str = HYBRID_COLLECTION_NAME,
    clinical_only: bool = False,
) -> list[dict]:
    """
    Retrieve medical evidence using hybrid search.

    Retrieval pipeline:
        1. Validate query and search parameters.
        2. Generate dense query embedding.
        3. Generate BM25 sparse query embedding.
        4. Apply optional clinical-content filtering.
        5. Search both vector representations.
        6. Combine rankings using RRF.
        7. Validate source citation metadata.
        8. Return ranked medical evidence.

    Important:
        - Fusion scores are not clinical confidence scores.
        - Source text is preserved without generating answers.
        - Clinical filtering is optional.
        - All indexed content remains available when
          clinical_only=False.
    """

    # --------------------------------------------------------
    # Step 1: Validate search query
    # --------------------------------------------------------

    if not isinstance(query, str) or not query.strip():
        raise ValueError(
            "Medical query must be non-empty"
        )

    # --------------------------------------------------------
    # Step 2: Validate top_k
    # --------------------------------------------------------

    if (
        not isinstance(top_k, int)
        or isinstance(top_k, bool)
        or not 1 <= top_k <= 50
    ):
        raise ValueError(
            "top_k must be between 1 and 50"
        )

    # --------------------------------------------------------
    # Step 3: Validate candidate_limit
    # --------------------------------------------------------

    if (
        not isinstance(candidate_limit, int)
        or isinstance(candidate_limit, bool)
        or candidate_limit < top_k
    ):
        raise ValueError(
            "candidate_limit must be an integer >= top_k"
        )

    # --------------------------------------------------------
    # Step 4: Validate clinical_only
    # --------------------------------------------------------

    if not isinstance(clinical_only, bool):
        raise ValueError(
            "clinical_only must be a boolean"
        )

    # --------------------------------------------------------
    # Step 5: Verify Qdrant collection
    # --------------------------------------------------------

    if not client.collection_exists(collection_name):
        raise ValueError(
            f"Hybrid collection not found: {collection_name}"
        )

    # --------------------------------------------------------
    # Step 6: Prepare query embeddings
    # --------------------------------------------------------

    query = query.strip()

    dense_vector = embed_query(query)

    sparse_vector = sparse_embed_query(query)

    if not sparse_vector["indices"]:
        raise ValueError(
            "Query has no searchable BM25 terms"
        )

    # --------------------------------------------------------
    # Step 7: Build optional clinical filter
    # --------------------------------------------------------

    clinical_filter = build_clinical_filter(
        clinical_only=clinical_only
    )

    # --------------------------------------------------------
    # Step 8: Hybrid retrieval using Qdrant RRF
    # --------------------------------------------------------

    response = client.query_points(
        collection_name=collection_name,

        prefetch=[
            # Dense semantic search
            models.Prefetch(
                query=dense_vector,
                using=DENSE_VECTOR_NAME,
                limit=candidate_limit,
                filter=clinical_filter,
            ),

            # BM25 sparse keyword search
            models.Prefetch(
                query=models.SparseVector(
                    indices=sparse_vector["indices"],
                    values=sparse_vector["values"],
                ),
                using=SPARSE_VECTOR_NAME,
                limit=candidate_limit,
                filter=clinical_filter,
            ),
        ],

        # Reciprocal Rank Fusion
        query=models.FusionQuery(
            fusion=models.Fusion.RRF,
        ),

        limit=top_k,
        with_payload=True,
        with_vectors=False,
    )

    # --------------------------------------------------------
    # Step 9: Validate and format retrieved evidence
    # --------------------------------------------------------

    evidence = []

    for rank, hit in enumerate(
        response.points,
        start=1,
    ):

        payload = hit.payload or {}

        # Check required citation metadata.
        missing = [
            field
            for field in REQUIRED_EVIDENCE_FIELDS
            if (
                field not in payload
                or payload[field] is None
                or payload[field] == ""
            )
        ]

        if missing:
            raise ValueError(
                f"Medical evidence missing metadata: {missing}"
            )

        # Validate PDF page number.
        page = payload["page"]

        if (
            not isinstance(page, int)
            or isinstance(page, bool)
            or page < 1
        ):
            raise ValueError(
                "Invalid evidence page number"
            )

        # Validate RRF fusion score.
        score = float(hit.score)

        if not math.isfinite(score):
            raise ValueError(
                "Invalid fusion score"
            )

        # Preserve all medical source metadata.
        evidence.append({
            **payload,
            "point_id": str(hit.id),
            "rank": rank,
            "fusion_score": score,
            "retrieval_method": "hybrid_rrf",
        })

    # --------------------------------------------------------
    # Step 10: Return source-grounded evidence
    # --------------------------------------------------------

    return evidence