
from qdrant_client import QdrantClient, models

from medical_rag.embedder import (
    EMBEDDING_MODEL,
    EMBEDDING_DIMENSION,
)
from medical_rag.sparse_embedder import SPARSE_MODEL


# ============================================================
# Collection Names
# ============================================================

# Original hybrid collection (Chunking V1).
HYBRID_COLLECTION_NAME = (
    "medical_guidelines_hybrid_bge_small_en_v15_bm25"
)

# Previous structure-aware collection (Chunking V2).
HYBRID_V2_COLLECTION_NAME = (
    f"{HYBRID_COLLECTION_NAME}_chunkv2"
)

# New collection with improved TOC boundary detection.
# Chunker revision: V2.4
HYBRID_V24_COLLECTION_NAME = (
    f"{HYBRID_COLLECTION_NAME}_chunkv24"
)


# ============================================================
# Vector Configuration
# ============================================================

DENSE_VECTOR_NAME = "dense"
SPARSE_VECTOR_NAME = "bm25"


# ============================================================
# Hybrid Collection Management
# ============================================================

def ensure_hybrid_collection(
    client: QdrantClient,
    collection_name: str = HYBRID_COLLECTION_NAME,
) -> None:
    """
    Create or validate a hybrid medical search collection.

    Supported collections:
        V1:
            Original fixed-size chunking.

        V2:
            Previous structure-aware chunking.

        V2.4:
            Structure-aware chunking with improved
            Table of Contents boundary detection.

    Safety:
        - Keep existing collection names unchanged.
        - Validate dense and sparse vector settings.
        - Verify model and chunking metadata.
        - Never recreate or delete existing collections.
    """

    # --------------------------------------------------------
    # Step 1: Expected Model Metadata
    # --------------------------------------------------------

    expected_metadata = {
        "dense_model": EMBEDDING_MODEL,
        "sparse_model": SPARSE_MODEL,
        "schema_version": "1",
    }

    # Both V2 collections use the structure-aware
    # chunking family.
    if collection_name in (
        HYBRID_V2_COLLECTION_NAME,
        HYBRID_V24_COLLECTION_NAME,
    ):
        expected_metadata["chunking_version"] = (
            "v2_section_aware"
        )

    # V2.4 has an additional revision identifier.
    # This metadata distinguishes it from the old V2 index.
    if collection_name == HYBRID_V24_COLLECTION_NAME:
        expected_metadata["chunking_revision"] = (
            "v2.4_toc_boundaries"
        )

    # --------------------------------------------------------
    # Step 2: Validate Existing Collection
    # --------------------------------------------------------

    if client.collection_exists(collection_name):
        info = client.get_collection(collection_name)

        dense_vectors = info.config.params.vectors
        sparse_vectors = info.config.params.sparse_vectors

        if not isinstance(dense_vectors, dict):
            raise ValueError(
                "Existing collection has invalid "
                "dense configuration"
            )

        dense_config = dense_vectors.get(
            DENSE_VECTOR_NAME
        )

        if (
            dense_config is None
            or dense_config.size != EMBEDDING_DIMENSION
            or dense_config.distance != models.Distance.COSINE
        ):
            raise ValueError(
                "Existing collection has incompatible "
                "dense vectors"
            )

        sparse_config = (
            sparse_vectors.get(SPARSE_VECTOR_NAME)
            if sparse_vectors
            else None
        )

        if (
            sparse_config is None
            or sparse_config.modifier != models.Modifier.IDF
        ):
            raise ValueError(
                "Existing collection has incompatible "
                "sparse vectors"
            )

        if info.config.metadata != expected_metadata:
            raise ValueError(
               "Existing collection has incompatible "
                "model metadata or chunking configuration"
           )

        # Collection exists and is compatible.
        return

    # --------------------------------------------------------
    # Step 3: Create a New Hybrid Collection
    # --------------------------------------------------------

    client.create_collection(
        collection_name=collection_name,
        vectors_config={
            DENSE_VECTOR_NAME: models.VectorParams(
                size=EMBEDDING_DIMENSION,
                distance=models.Distance.COSINE,
            )
        },
        sparse_vectors_config={
            SPARSE_VECTOR_NAME: models.SparseVectorParams(
                modifier=models.Modifier.IDF,
            )
        },
        metadata=expected_metadata,
    )

