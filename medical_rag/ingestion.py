import hashlib
from pathlib import Path

from medical_rag.source_verifier import load_verified_sources
from medical_rag.layout_loader import load_layout_aware_pdf
from medical_rag.preprocessor import preprocess_pages
from medical_rag.chunker import chunk_pages
from medical_rag.content_classifier import classify_medical_chunks


def prepare_medical_chunks(
    manifest_path: str | Path,
    documents_dir: str | Path,
    chunk_size: int = 250,
    overlap: int = 50,
) -> list[dict]:
    """
    Prepare verified medical guidelines for vector indexing.

    Workflow:
        Verify -> Extract -> Preprocess -> Chunk -> Enrich
    """

    # Verify all registered documents before processing.
    verified_sources = load_verified_sources(
        manifest_path,
        documents_dir,
    )

    all_chunks = []

    for source, pdf_path in verified_sources:

        # 1. Extract PDF text with layout awareness.
        pages = load_layout_aware_pdf(pdf_path)

        # 2. Apply conservative medical text cleaning.
        cleaned_pages = preprocess_pages(pages)

        # 3. Split the document into searchable chunks.
        chunks = chunk_pages(
            cleaned_pages,
            chunk_size=chunk_size,
            overlap=overlap,
        )

        if not chunks:
            raise ValueError(
                f"No searchable text for source: {source.source_id}"
            )

        # 4. Preserve source identity and citation metadata.
        for chunk in chunks:

            unique_key = (
                f"{source.source_id}|"
                f"{source.sha256}|"
                f"{chunk['page']}|"
                f"{chunk['chunk_index']}|"
                f"{chunk['text']}"
            )

            chunk_id = hashlib.sha256(
                unique_key.encode("utf-8")
            ).hexdigest()

            all_chunks.append({
                **chunk,
                "chunk_id": chunk_id,
                "source_id": source.source_id,
                "source_title": source.title,
                "source_url": str(source.source_url),
                "organization": source.organization,
                "document_type": source.document_type,
                "version": source.version,
                "publication_date": (
                    source.publication_date.isoformat()
                    if source.publication_date else None
                ),
                "retrieved_date": (
                    source.retrieved_date.isoformat()
                ),
                "jurisdiction": source.jurisdiction,
                "clinical_topics": source.clinical_topics,
                "document_sha256": source.sha256,
            })

    return classify_medical_chunks(all_chunks)