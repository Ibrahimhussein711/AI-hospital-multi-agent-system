from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Chunk:
    text: str
    metadata: dict = field(default_factory=dict)


def clean_text(text: str) -> str:
    text = text.replace("\r\n", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def chunk_text(
    text: str,
    *,
    chunk_size: int = 800,
    overlap: int = 120,
    metadata: dict | None = None
) -> list[Chunk]:
    """Character-window chunker with heading awareness and overlap.

    Preserves markdown section headings in chunk metadata for evidence traceability.
    """
    if chunk_size <= overlap:
        raise ValueError("chunk_size must be greater than overlap")

    text = clean_text(text)
    if not text:
        return []

    # First, identify markdown sections (lines starting with # or ##)
    section_pattern = re.compile(r"^(#{1,3}\s+.+)$", re.MULTILINE)
    matches = list(section_pattern.finditer(text))

    chunks: list[Chunk] = []
    base_meta = dict(metadata or {})

    if not matches:
        # No markdown headings, standard sliding window
        return _sliding_window_chunks(text, chunk_size, overlap, base_meta)

    # If headings exist, chunk section by section to avoid mixing sections
    for i, match in enumerate(matches):
        heading = match.group(1).lstrip("#").strip()
        sec_start = match.start()
        sec_end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        sec_text = text[sec_start:sec_end].strip()

        sec_meta = {**base_meta, "section": heading}
        sec_chunks = _sliding_window_chunks(sec_text, chunk_size, overlap, sec_meta, start_index=len(chunks))
        chunks.extend(sec_chunks)

    return chunks


def _sliding_window_chunks(
    text: str,
    chunk_size: int,
    overlap: int,
    metadata: dict,
    start_index: int = 0
) -> list[Chunk]:
    chunks: list[Chunk] = []
    start = 0
    idx = start_index

    while start < len(text):
        end = min(start + chunk_size, len(text))
        if end < len(text):
            boundary = text.rfind("\n", start, end)
            if boundary == -1:
                boundary = text.rfind(". ", start, end)
            if boundary != -1 and boundary > start + chunk_size // 2:
                end = boundary + 1

        chunk_text_value = text[start:end].strip()
        if chunk_text_value:
            chunks.append(Chunk(
                text=chunk_text_value,
                metadata={**metadata, "chunk_index": idx}
            ))
            idx += 1

        if end >= len(text):
            break
        start = max(end - overlap, start + 1)

    return chunks
