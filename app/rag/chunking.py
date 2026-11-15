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


def chunk_text(text: str, *, chunk_size: int = 800, overlap: int = 120, metadata: dict | None = None) -> list[Chunk]:
    """Simple, dependency-free character-window chunker with overlap.

    Documented tradeoff (docs/rag.md): a token-aware splitter would pack
    context more efficiently, but a character-window splitter has no
    tokenizer dependency, is trivial to reason about/test, and is good
    enough for the guideline-style documents this project targets.
    """
    if chunk_size <= overlap:
        raise ValueError("chunk_size must be greater than overlap")

    text = clean_text(text)
    if not text:
        return []

    chunks: list[Chunk] = []
    start = 0
    index = 0
    while start < len(text):
        end = min(start + chunk_size, len(text))
        # Prefer to break on a sentence/paragraph boundary near the end.
        if end < len(text):
            boundary = text.rfind("\n", start, end)
            if boundary == -1:
                boundary = text.rfind(". ", start, end)
            if boundary != -1 and boundary > start + chunk_size // 2:
                end = boundary + 1

        chunk_text_value = text[start:end].strip()
        if chunk_text_value:
            chunks.append(Chunk(text=chunk_text_value, metadata={**(metadata or {}), "chunk_index": index}))
            index += 1

        if end >= len(text):
            break
        start = max(end - overlap, start + 1)

    return chunks
