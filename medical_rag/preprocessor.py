import math
import re
from collections import Counter, defaultdict


def normalize_repeated_line(text: str) -> str:
    """
    Normalize text for exact-content repetition detection.

    Preserve numbers, medical units, and clinical values.
    """
    text = text.casefold().strip()
    text = re.sub(r"\s+", " ", text)
    return text



def is_safe_boilerplate(line: str) -> bool:
    """
    Recognize a conservative list of non-clinical
    running headers.

    Never classify medical statements as boilerplate
    just because they repeat across pages.
    """
    normalized = normalize_repeated_line(line)

    known_headers = {
        "circulation clinical guideline",
        "clinical statements and guidelines",
        "2021 chest pain guideline",
    }

    return normalized in known_headers


def clean_whitespace(text: str) -> str:
    """Normalize whitespace without changing clinical meaning."""
    text = text.replace("\u00ad", "")
    text = text.replace("\u00a0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def preprocess_pages(pages: list[dict]) -> list[dict]:
    """
    Remove highly repetitive page-boundary boilerplate.

    Preserve clinical text, negations, numeric values,
    medical units, source metadata, and PDF page numbers.
    """

    if not pages:
        return []

    pages_per_source = Counter(
        page["source"] for page in pages
    )

    line_frequency = defaultdict(set)

    # Identify repeated candidate lines near page boundaries.
    for page in pages:
        lines = page["text"].splitlines()
        source = page["source"]
        page_number = page["page"]

        boundary_indices = set(range(min(3, len(lines))))
        boundary_indices.update(
            range(max(0, len(lines) - 3), len(lines))
        )

        for index in boundary_indices:
            line = lines[index].strip()

            if not 12 <= len(line) <= 200:
                continue

            normalized = normalize_repeated_line(line)

            line_frequency[(source, normalized)].add(
                page_number
            )

    cleaned_pages = []

    for page in pages:
        lines = page["text"].splitlines()
        source = page["source"]

        required_frequency = max(
            3,
            math.ceil(pages_per_source[source] * 0.30),
        )

        boundary_indices = set(range(min(3, len(lines))))
        boundary_indices.update(
            range(max(0, len(lines) - 3), len(lines))
        )

        retained_lines = []
        removed_count = 0

        for index, line in enumerate(lines):
            stripped = line.strip()

            if (
                index in boundary_indices
                and 12 <= len(stripped) <= 200
            ):
                normalized = normalize_repeated_line(
                    stripped
                )

                occurrences = len(
                    line_frequency[(source, normalized)]
                )

                if ( occurrences >= required_frequency and is_safe_boilerplate(stripped)):
                    removed_count += 1
                    continue

            retained_lines.append(line)

        cleaned_pages.append({
            **page,
            "text": clean_whitespace(
                "\n".join(retained_lines)
            ),
            "removed_repeated_lines": removed_count,
        })

    return cleaned_pages