import uuid

from qdrant_client import QdrantClient, models

from medical_rag.embedder import validate_vector
from medical_rag.vector_store import (
    COLLECTION_NAME,
    ensure_collection,
)


def index_embedded_chunks(
    client: QdrantClient,
    embedded_chunks: list[dict],
    collection_name: str = COLLECTION_NAME,
    batch_size: int = 64,
) -> int:
    """
    Index medical embeddings with traceable source metadata.

    Stable point IDs make repeated indexing idempotent.
    """

    if batch_size <= 0:
        raise ValueError("batch_size must be positive")

    if not embedded_chunks:
        return 0

    points = []
    seen_ids = set()

    # Validate all chunks before writing to the database.
    for chunk in embedded_chunks:
        required_fields = (
            "chunk_id",
            "text",
            "source_id",
            "source",
            "page",
            "source_url",
        )

        for field in required_fields:
            if field not in chunk:
                raise ValueError(f"Missing field: {field}")

        if not all(
            isinstance(chunk[field], str)
            and chunk[field].strip()
            for field in required_fields
            if field != "page"
        ):
            raise ValueError("Invalid chunk metadata")

        if (
            not isinstance(chunk["page"], int)
            or isinstance(chunk["page"], bool)
            or chunk["page"] < 1
        ):
            raise ValueError("Invalid PDF page number")

        chunk_id = chunk["chunk_id"]

        if chunk_id in seen_ids:
            raise ValueError(f"Duplicate chunk ID: {chunk_id}")

        seen_ids.add(chunk_id)

        if "embedding" not in chunk:
            raise ValueError("Missing embedding")

        vector = validate_vector(chunk["embedding"])

        # Qdrant supports UUID point identifiers.
        point_id = str(
            uuid.uuid5(
                uuid.NAMESPACE_URL,
                f"medical-rag/{chunk_id}",
            )
        )

        # Preserve all citation metadata, but do not
        # duplicate the embedding inside the payload.
        payload = {
            key: value
            for key, value in chunk.items()
            if key != "embedding"
        }

        points.append(
            models.PointStruct(
                id=point_id,
                vector=vector,
                payload=payload,
            )
        )

    ensure_collection(
        client,
        collection_name=collection_name,
    )

    # Batch uploads to control memory and request size.
    for start in range(0, len(points), batch_size):
        batch = points[start:start + batch_size]

        client.upsert(
            collection_name=collection_name,
            points=batch,
            wait=True,
        )

    return len(points)