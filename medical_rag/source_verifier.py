import hashlib
import json
from pathlib import Path

from medical_rag.source_registry import MedicalSource


def compute_sha256(file_path: str | Path) -> str:
    """Calculate the SHA-256 checksum of a document."""

    path = Path(file_path)

    if not path.is_file():
        raise FileNotFoundError(f"Document not found: {path}")

    digest = hashlib.sha256()

    with path.open("rb") as file:
        for block in iter(lambda: file.read(1024 * 1024), b""):
            digest.update(block)

    return digest.hexdigest()


def load_verified_sources(
    manifest_path: str | Path,
    documents_dir: str | Path,
) -> list[tuple[MedicalSource, Path]]:
    """
    Load medical source metadata and verify
    the integrity of each local PDF.
    """

    with Path(manifest_path).open(
        "r", encoding="utf-8"
    ) as file:
        manifest = json.load(file)

    if (
        not isinstance(manifest, dict)
        or not isinstance(manifest.get("sources"), list)
        or not manifest["sources"]
    ):
        raise ValueError(
            "Manifest must contain a non-empty sources list"
        )

    base_dir = Path(documents_dir).resolve()

    verified = []
    seen_ids = set()
    seen_filenames = set()

    for record in manifest["sources"]:
        source = MedicalSource.model_validate(record)

        if source.source_id in seen_ids:
            raise ValueError(
                f"Duplicate source ID: {source.source_id}"
            )

        if source.local_filename in seen_filenames:
            raise ValueError(
                f"Duplicate filename: {source.local_filename}"
            )

        pdf_path = (
            base_dir / source.local_filename
        ).resolve()

        if pdf_path.parent != base_dir:
            raise ValueError(
                "Document path must stay inside the source directory"
            )

        actual_hash = compute_sha256(pdf_path)

        if actual_hash.lower() != source.sha256.lower():
            raise ValueError(
                f"SHA-256 mismatch: {source.local_filename}"
            )

        seen_ids.add(source.source_id)
        seen_filenames.add(source.local_filename)

        verified.append((source, pdf_path))

    return verified