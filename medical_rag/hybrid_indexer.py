
import uuid

from qdrant_client import QdrantClient, models

from medical_rag.embedder import (
    embed_chunks,
    validate_vector,
)
from medical_rag.sparse_embedder import (
    sparse_embed_chunks,
)
from medical_rag.hybrid_store import (
    HYBRID_COLLECTION_NAME,
    HYBRID_V2_COLLECTION_NAME,
    HYBRID_V24_COLLECTION_NAME,
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
    ensure_hybrid_collection,
)


# ============================================================
# Medical Evidence Requirements
# ============================================================

REQUIRED_FIELDS = (
    "chunk_id",
    "text",
    "source_id",
    "source",
    "source_url",
    "page",
)

V2_CHUNKING_VERSION = "v2_section_aware"
V24_CHUNKING_REVISION = "v2.4_toc_boundaries"


# ============================================================
# Medical Chunk Validation
# ============================================================

def validate_medical_chunks(
    chunks: list[dict],
) -> None:
    """Validate medical evidence before indexing."""

    seen_ids = set()

    for chunk in chunks:

        if not isinstance(chunk, dict):
            raise ValueError(
                "Each chunk must be a dictionary"
            )

        for field in REQUIRED_FIELDS:
            if field not in chunk:
                raise ValueError(
                    f"Missing field: {field}"
                )

        for field in REQUIRED_FIELDS:

            if field == "page":
                continue

            value = chunk[field]

            if (
                not isinstance(value, str)
                or not value.strip()
            ):
                raise ValueError(
                    f"Invalid field: {field}"
                )

        page = chunk["page"]

        if (
            not isinstance(page, int)
            or isinstance(page, bool)
            or page < 1
        ):
            raise ValueError(
                "Invalid PDF page number"
            )

        chunk_id = chunk["chunk_id"]

        if chunk_id in seen_ids:
            raise ValueError(
                f"Duplicate chunk ID: {chunk_id}"
            )

        seen_ids.add(chunk_id)


# ============================================================
# Chunking Compatibility Validation
# ============================================================

def validate_chunking_compatibility(
    chunks: list[dict],
    collection_name: str,
) -> None:
    """
    Prevent indexing incompatible chunking revisions.

    V1 collection:
        Legacy chunks only.

    V2 collection:
        Original structure-aware chunks without
        a chunking_revision.

    V2.4 collection:
        Structure-aware chunks with the exact
        v2.4_toc_boundaries revision.

    Reject unknown collections.
    """

    if collection_name == HYBRID_COLLECTION_NAME:

        for chunk in chunks:

            version = chunk.get("chunking_version")
            revision = chunk.get("chunking_revision")

            if (
                version not in (None, "v1")
                or revision is not None
            ):
                raise ValueError(
                    "Incompatible chunking version: "
                    "V1 collection requires legacy chunks"
                )

    elif collection_name == HYBRID_V2_COLLECTION_NAME:

        for chunk in chunks:

            version = chunk.get("chunking_version")
            revision = chunk.get("chunking_revision")

            if (
                version != V2_CHUNKING_VERSION
                or revision is not None
            ):
                raise ValueError(
                    "Incompatible chunking revision: "
                    "Original V2 collection requires "
                    "V2 chunks without a revision"
                )

    elif collection_name == HYBRID_V24_COLLECTION_NAME:

        for chunk in chunks:

            version = chunk.get("chunking_version")
            revision = chunk.get("chunking_revision")

            if (
                version != V2_CHUNKING_VERSION
                or revision != V24_CHUNKING_REVISION
            ):
                raise ValueError(
                    "Incompatible chunking revision: "
                    "V2.4 collection requires "
                    f"{V24_CHUNKING_REVISION}"
                )

    else:

        raise ValueError(
            "Unknown collection name: explicit chunking "
            "compatibility configuration is required"
        )


# ============================================================
# Hybrid Medical Indexing
# ============================================================

def index_hybrid_chunks(
    client: QdrantClient,
    chunks: list[dict],
    collection_name: str = HYBRID_COLLECTION_NAME,
    batch_size: int = 32,
) -> int:
    """
    Index medical chunks using Dense + BM25 embeddings.

    Processing:
        1. Validate batch size.
        2. Validate medical citation metadata.
        3. Validate chunking compatibility.
        4. Ensure a compatible Qdrant collection.
        5. Generate dense and sparse embeddings.
        6. Preserve original medical metadata.
        7. Upsert points with deterministic UUIDs.

    Version mismatches are rejected before accessing
    the Qdrant collection.
    """

    # --------------------------------------------------------
    # Step 1: Validate batch size
    # --------------------------------------------------------

    if (
        not isinstance(batch_size, int)
        or isinstance(batch_size, bool)
        or batch_size <= 0
    ):
        raise ValueError(
            "batch_size must be positive"
        )

    if not chunks:
        return 0

    # --------------------------------------------------------
    # Step 2: Validate all chunks
    # --------------------------------------------------------

    validate_medical_chunks(chunks)

    # --------------------------------------------------------
    # Step 3: Validate version and revision
    # --------------------------------------------------------

    validate_chunking_compatibility(
        chunks,
        collection_name,
    )

    # --------------------------------------------------------
    # Step 4: Create or validate collection
    # --------------------------------------------------------

    ensure_hybrid_collection(
        client,
        collection_name=collection_name,
    )

    indexed_count = 0

    # --------------------------------------------------------
    # Step 5: Process batches
    # --------------------------------------------------------

    for start in range(0, len(chunks), batch_size):

        batch = chunks[start:start + batch_size]

        # Dense semantic embeddings
        dense_chunks = embed_chunks(batch)

        # BM25 sparse embeddings
        hybrid_chunks = sparse_embed_chunks(
            dense_chunks
        )

        points = []

        for chunk in hybrid_chunks:

            dense_vector = validate_vector(
                chunk["embedding"]
            )

            sparse_vector = chunk[
                "sparse_embedding"
            ]

            # Preserve source, page, section, content type,
            # document region, version and revision.
            payload = {
                key: value
                for key, value in chunk.items()
                if key not in (
                    "embedding",
                    "sparse_embedding",
                )
            }

            # Stable point IDs for repeat indexing.
            point_id = str(
                uuid.uuid5(
                    uuid.NAMESPACE_URL,
                    f"medical-rag/{chunk['chunk_id']}",
                )
            )

            points.append(
                models.PointStruct(
                    id=point_id,
                    vector={
                        DENSE_VECTOR_NAME: dense_vector,
                        SPARSE_VECTOR_NAME: models.SparseVector(
                            indices=sparse_vector["indices"],
                            values=sparse_vector["values"],
                        ),
                    },
                    payload=payload,
                )
            )

        # ----------------------------------------------------
        # Step 6: Save batch to Qdrant
        # ----------------------------------------------------

        client.upsert(
            collection_name=collection_name,
            points=points,
            wait=True,
        )

        indexed_count += len(points)

    return indexed_count
