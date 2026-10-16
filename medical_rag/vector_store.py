from pathlib import Path

from qdrant_client import QdrantClient, models

from medical_rag.embedder import EMBEDDING_DIMENSION


QDRANT_PATH = Path(".rag_qdrant")

# Model-specific collection to prevent mixing
# incompatible embedding models.
COLLECTION_NAME = "medical_guidelines_bge_small_en_v15"


def get_qdrant_client(
    storage_path: str | Path = QDRANT_PATH,
) -> QdrantClient:
    """Connect to a persistent local Qdrant database."""

    path = Path(storage_path)
    path.mkdir(parents=True, exist_ok=True)

    return QdrantClient(path=str(path))


def ensure_collection(
    client: QdrantClient,
    collection_name: str = COLLECTION_NAME,
    vector_size: int = EMBEDDING_DIMENSION,
) -> None:
    """
    Create a medical vector collection if missing.

    Validate existing vector configuration to avoid
    mixing incompatible embeddings.
    """

    if vector_size <= 0:
        raise ValueError("Vector size must be positive")

    if client.collection_exists(collection_name):
        info = client.get_collection(collection_name)
        vectors = info.config.params.vectors

        if (
            not isinstance(vectors, models.VectorParams)
            or vectors.size != vector_size
            or vectors.distance != models.Distance.COSINE
        ):
            raise ValueError(
                "Existing collection has an incompatible "
                "vector configuration"
            )

        return

    client.create_collection(
        collection_name=collection_name,
        vectors_config=models.VectorParams(
            size=vector_size,
            distance=models.Distance.COSINE,
        ),
    )