def chunk_pages(
    pages: list[dict],
    chunk_size: int = 250,
    overlap: int = 50,
) -> list[dict]:
    """
    Split document pages into overlapping word-based chunks.
    Preserve source and page metadata for citations.
    """

    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")

    if not 0 <= overlap < chunk_size:
        raise ValueError(
            "overlap must be >= 0 and smaller than chunk_size"
        )

    chunks = []
    step = chunk_size - overlap

    for page in pages:
        words = page["text"].split()

        if not words:
            continue

        for chunk_index, start in enumerate(
            range(0, len(words), step)
        ):
            chunk_words = words[start:start + chunk_size]

            if not chunk_words:
                break

            chunks.append({
                "text": " ".join(chunk_words),
                "source": page["source"],
                "page": page["page"],
                "chunk_index": chunk_index,
            })

            if start + chunk_size >= len(words):
                break

    return chunks