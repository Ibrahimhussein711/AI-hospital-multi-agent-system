
from medical_rag.ingestion import prepare_medical_chunks

from medical_rag.hybrid_indexer import (
    index_hybrid_chunks,
    validate_medical_chunks,
    validate_chunking_compatibility,
)

from medical_rag.hybrid_store import (
    HYBRID_COLLECTION_NAME,
    HYBRID_V2_COLLECTION_NAME,
    HYBRID_V24_COLLECTION_NAME,
    ensure_hybrid_collection,
)

from medical_rag.vector_store import get_qdrant_client


MANIFEST_PATH = "data/medical_guidelines/manifest.json"
DOCUMENTS_DIR = "data/medical_guidelines"

EXPECTED_CHUNKS = 430
EXPECTED_VERSION = "v2_section_aware"
EXPECTED_REVISION = "v2.4_toc_boundaries"


def count_points(client, collection_name):
    return client.count(
        collection_name=collection_name,
        exact=True,
    ).count


def main():
    client = get_qdrant_client()

    try:
        # 1. Verify existing collections.
        for name in (
            HYBRID_COLLECTION_NAME,
            HYBRID_V2_COLLECTION_NAME,
            HYBRID_V24_COLLECTION_NAME,
        ):
            if not client.collection_exists(name):
                raise RuntimeError(
                    f"Required collection not found: {name}"
                )

        ensure_hybrid_collection(
            client,
            HYBRID_V24_COLLECTION_NAME,
        )

        # 2. Record existing point counts.
        v1_before = count_points(
            client, HYBRID_COLLECTION_NAME
        )
        v2_before = count_points(
            client, HYBRID_V2_COLLECTION_NAME
        )
        v24_before = count_points(
            client, HYBRID_V24_COLLECTION_NAME
        )

        print("=== BEFORE INDEXING ===", flush=True)
        print("V1 points:", v1_before, flush=True)
        print("V2 points:", v2_before, flush=True)
        print("V2.4 points:", v24_before, flush=True)

        # Never mix new and previously indexed data.
        if v24_before != 0:
            raise RuntimeError(
                "V2.4 collection is not empty. "
                "Review existing data before indexing."
            )

        # 3. Prepare the improved medical chunks.
        print(
            "\nPreparing V2.4 medical chunks...",
            flush=True,
        )

        chunks = prepare_medical_chunks(
            manifest_path=MANIFEST_PATH,
            documents_dir=DOCUMENTS_DIR,
            chunk_size=220,
            overlap=30,
            chunking_version="v2",
        )

        print(
            "Prepared chunks:",
            len(chunks),
            flush=True,
        )

        # 4. Check expected chunk count.
        if len(chunks) != EXPECTED_CHUNKS:
            raise RuntimeError(
                f"Expected {EXPECTED_CHUNKS} chunks, "
                f"but received {len(chunks)}"
            )

        # 5. Check unique IDs.
        unique_ids = {
            chunk["chunk_id"]
            for chunk in chunks
        }

        if len(unique_ids) != len(chunks):
            raise RuntimeError(
                "Duplicate chunk IDs detected"
            )

        # 6. Validate version and revision.
        if any(
            chunk.get("chunking_version")
            != EXPECTED_VERSION
            or chunk.get("chunking_revision")
            != EXPECTED_REVISION
            for chunk in chunks
        ):
            raise RuntimeError(
                "Invalid V2.4 chunking metadata"
            )

        # 7. Verify bibliography and TOC classification.
        for chunk in chunks:
            region = chunk.get("document_region")
            content_type = chunk.get("content_type")

            if region in (
                "bibliography",
                "table_of_contents",
            ) and region != content_type:
                raise RuntimeError(
                    "Document region classification mismatch"
                )

        # 8. Validate all chunks before indexing.
        validate_medical_chunks(chunks)

        validate_chunking_compatibility(
            chunks,
            HYBRID_V24_COLLECTION_NAME,
        )

        # 9. Generate dense + BM25 embeddings.
        print(
            "\nStarting V2.4 hybrid indexing...",
            flush=True,
        )

        indexed = index_hybrid_chunks(
            client=client,
            chunks=chunks,
            collection_name=HYBRID_V24_COLLECTION_NAME,
            batch_size=32,
        )

        # 10. Verify final counts.
        v1_after = count_points(
            client, HYBRID_COLLECTION_NAME
        )
        v2_after = count_points(
            client, HYBRID_V2_COLLECTION_NAME
        )
        v24_after = count_points(
            client, HYBRID_V24_COLLECTION_NAME
        )

        print("\n=== INDEXING RESULTS ===")
        print("Indexed chunks:", indexed)
        print("V1 points:", v1_after)
        print("V2 points:", v2_after)
        print("V2.4 points:", v24_after)

        if indexed != len(chunks):
            raise RuntimeError(
                "Not all chunks were indexed"
            )

        if v24_after != len(chunks):
            raise RuntimeError(
                "V2.4 point count mismatch"
            )

        if (
            v1_after != v1_before
            or v2_after != v2_before
        ):
            raise RuntimeError(
                "Older collection count changed"
            )

        print(
            "\nV2.4 HYBRID INDEXING SUCCESSFUL!"
        )

    finally:
        client.close()


if __name__ == "__main__":
    main()
