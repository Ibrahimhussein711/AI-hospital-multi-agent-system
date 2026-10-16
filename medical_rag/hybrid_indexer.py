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
    DENSE_VECTOR_NAME,
    SPARSE_VECTOR_NAME,
    ensure_hybrid_collection,
)


REQUIRED_FIELDS = (
    "chunk_id",
    "text",
    "source_id",
    "source",
    "source_url",
    "page",
)


def validate_medical_chunks(chunks: list[dict]) -> None:
    """Validate clinical source metadata before indexing."""

    seen_ids = set()

    for chunk in chunks:
        if not isinstance(chunk, dict):
            raise ValueError("Each chunk must be a dictionary")

        for field in REQUIRED_FIELDS:
            if field not in chunk:
                raise ValueError(f"Missing field: {field}")

        for field in REQUIRED_FIELDS:
            if field == "page":
                continue

            value = chunk[field]

            if not isinstance(value, str) or not value.strip():
                raise ValueError(f"Invalid field: {field}")

        page = chunk["page"]

        if (
            not isinstance(page, int)
            or isinstance(page, bool)
            or page < 1
        ):
            raise ValueError("Invalid PDF page number")

        chunk_id = chunk["chunk_id"]

        if chunk_id in seen_ids:
            raise ValueError(
                f"Duplicate chunk ID: {chunk_id}"
            )

        seen_ids.add(chunk_id)


def index_hybrid_chunks(
    client: QdrantClient,
    chunks: list[dict],
    collection_name: str = HYBRID_COLLECTION_NAME,
    batch_size: int = 32,
) -> int:
    """
    Index medical documents with dense and sparse vectors.

    - Validate source metadata
    - Generate semantic embeddings
    - Generate BM25 sparse embeddings
    - Preserve clinical citation metadata
    - Use stable UUIDs for repeated indexing
    """

    if (
        not isinstance(batch_size, int)
        or isinstance(batch_size, bool)
        or batch_size <= 0
    ):
        raise ValueError("batch_size must be positive")

    if not chunks:
        return 0

    # Validate the input before writing any points.
    validate_medical_chunks(chunks)

    ensure_hybrid_collection(
        client,
        collection_name=collection_name,
    )

    indexed_count = 0

    for start in range(0, len(chunks), batch_size):
        batch = chunks[start:start + batch_size]

        # Generate dense vectors.
        dense_chunks = embed_chunks(batch)

        # Add BM25 sparse vectors to the same chunks.
        hybrid_chunks = sparse_embed_chunks(dense_chunks)

        points = []

        for chunk in hybrid_chunks:
            dense_vector = validate_vector(
                chunk["embedding"]
            )

            sparse_vector = chunk["sparse_embedding"]

            # Preserve the original medical source metadata.
            payload = {
                key: value
                for key, value in chunk.items()
                if key not in (
                    "embedding",
                    "sparse_embedding",
                )
            }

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

        client.upsert(
            collection_name=collection_name,
            points=points,
            wait=True,
        )

        indexed_count += len(points)

    return indexed_count