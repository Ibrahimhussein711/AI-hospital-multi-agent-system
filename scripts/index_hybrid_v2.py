
from medical_rag.ingestion import prepare_medical_chunks
from medical_rag.hybrid_indexer import index_hybrid_chunks
from medical_rag.hybrid_store import (
    HYBRID_COLLECTION_NAME,
    HYBRID_V2_COLLECTION_NAME,
)
from medical_rag.vector_store import get_qdrant_client


MANIFEST_PATH = "data/medical_guidelines/manifest.json"
DOCUMENTS_DIR = "data/medical_guidelines"

EXPECTED_CHUNKING_VERSION = "v2_section_aware"


def main():
    client = get_qdrant_client()

    try:
        # 1. Verify that both collections exist.
        if not client.collection_exists(HYBRID_COLLECTION_NAME):
            raise RuntimeError("Original V1 collection not found")

        if not client.collection_exists(HYBRID_V2_COLLECTION_NAME):
            raise RuntimeError("V2 collection not found")

        # 2. Preserve V1 and prevent accidental V2 mixing.
        v1_before = client.count(
            collection_name=HYBRID_COLLECTION_NAME,
            exact=True,
        ).count

        v2_before = client.count(
            collection_name=HYBRID_V2_COLLECTION_NAME,
            exact=True,
        ).count

        print(f"V1 points before: {v1_before}", flush=True)
        print(f"V2 points before: {v2_before}", flush=True)

        if v2_before != 0:
            raise RuntimeError(
                "V2 collection is not empty. "
                "Review existing points before indexing."
            )

        # 3. Prepare structure-aware medical chunks.
        print("Preparing V2 medical chunks...", flush=True)

        chunks = prepare_medical_chunks(
            manifest_path=MANIFEST_PATH,
            documents_dir=DOCUMENTS_DIR,
            chunk_size=220,
            overlap=30,
            chunking_version="v2",
        )

        print(f"Prepared chunks: {len(chunks)}", flush=True)

        # 4. Validate version and bibliography metadata.
        if any(
            chunk.get("chunking_version")
            != EXPECTED_CHUNKING_VERSION
            for chunk in chunks
        ):
            raise RuntimeError("Unexpected chunking version")

        if any(
            chunk.get("document_region") == "bibliography"
            and chunk.get("content_type") != "bibliography"
            for chunk in chunks
        ):
            raise RuntimeError(
                "Bibliography classification mismatch"
            )

        # 5. Generate dense + BM25 embeddings and index.
        print(
            "Starting V2 hybrid indexing. "
            "This may take several minutes...",
            flush=True,
        )

        indexed_count = index_hybrid_chunks(
            client=client,
            chunks=chunks,
            collection_name=HYBRID_V2_COLLECTION_NAME,
            batch_size=32,
        )

        # 6. Verify indexed point counts.
        v2_after = client.count(
            collection_name=HYBRID_V2_COLLECTION_NAME,
            exact=True,
        ).count

        v1_after = client.count(
            collection_name=HYBRID_COLLECTION_NAME,
            exact=True,
        ).count

        print("\n=== INDEXING RESULTS ===")
        print(f"Indexed chunks: {indexed_count}")
        print(f"V2 points: {v2_after}")
        print(f"V1 points before: {v1_before}")
        print(f"V1 points after: {v1_after}")

        if indexed_count != len(chunks):
            raise RuntimeError("Not all chunks were indexed")

        if v2_after != len(chunks):
            raise RuntimeError("V2 point count mismatch")

        if v1_after != v1_before:
            raise RuntimeError("V1 collection count changed")

        print("\nV2 HYBRID INDEXING SUCCESSFUL!")

    finally:
        client.close()


if __name__ == "__main__":
    main()
