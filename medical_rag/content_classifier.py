import re
from typing import Literal


# ============================================================
# Medical Content Types
# ============================================================

ContentType = Literal[
    "table_of_contents",
    "bibliography",
    "clinical_table",
    "clinical_recommendation",
    "clinical_discussion",
    "administrative",
]


# ============================================================
# Content Detection Patterns
# ============================================================

CONTENTS_PATTERN = re.compile(
    r"\bCONTENTS\s+"
    r"(?:Abstract|Introduction|Preamble|"
    r"Top\s+\d+|Executive\s+Summary)\b",
    re.IGNORECASE,
)

TABLE_PATTERN = re.compile(
    r"\bTable\s+\d+[A-Za-z]?\.",
    re.IGNORECASE,
)

RECOMMENDATION_PATTERN = re.compile(
    r"\bCOR\s+LOE\s+Recommendations\b"
    r"|\bRecommendations?\s+for\s+Patients\b",
    re.IGNORECASE,
)

REFERENCE_HEADING = re.compile(
    r"\bREFERENCES\b",
    re.IGNORECASE,
)

JOURNAL_CITATION = re.compile(
    r"\b(?:19|20)\d{2}\s*;\s*"
    r"\d+(?:\(\d+\))?\s*:"
    r"\s*[A-Za-z]?\d+",
)

NUMBERED_REFERENCE = re.compile(
    r"(?:^|\s)\d{1,3}\.\s+"
    r"[A-Z][A-Za-z'’-]+"
    r"(?:\s+[A-Z]{1,3})?,",
)


# ============================================================
# Individual Chunk Classification
# ============================================================

def classify_content(text: str) -> ContentType:
    """
    Classify medical document content conservatively.

    Supported categories:
        - table_of_contents
        - bibliography
        - clinical_table
        - clinical_recommendation
        - clinical_discussion

    Administrative sections are identified later using
    page-level context.

    Never remove clinical evidence based only on
    heuristic classification.
    """

    if not isinstance(text, str) or not text.strip():
        raise ValueError("Content must be non-empty text")

    normalized = " ".join(text.split())

    # Detect structured table of contents.
    # Avoid treating ordinary medical sentences containing
    # the word "contents" as a table of contents.
    if CONTENTS_PATTERN.search(normalized[:250]):
        return "table_of_contents"

    # Detect structured bibliography entries.
    numbered_refs = NUMBERED_REFERENCE.findall(normalized)
    journal_refs = JOURNAL_CITATION.findall(normalized)

    if (
        len(numbered_refs) >= 2
        and len(journal_refs) >= 1
    ) or (
        REFERENCE_HEADING.search(normalized[:150])
        and len(journal_refs) >= 1
    ):
        return "bibliography"

    # Detect clinical tables.
    if TABLE_PATTERN.search(normalized[:250]):
        return "clinical_table"

    # Detect clinical recommendations.
    if RECOMMENDATION_PATTERN.search(normalized):
        return "clinical_recommendation"

    # Conservative fallback:
    # Unknown content remains searchable until reviewed.
    return "clinical_discussion"


# ============================================================
# Administrative Disclosure Detection
# ============================================================

def is_administrative_disclosure(text: str) -> bool:
    """
    Identify financial and reviewer disclosure appendices.

    Do not classify an appendix as administrative
    simply because it contains the word "Appendix".

    Require both:
        1. An appendix heading.
        2. A recognized administrative disclosure indicator.
    """

    normalized = " ".join(text.casefold().split())

    has_appendix_heading = bool(
        re.search(
            r"\bappendix\s+\d+\s*\.",
            normalized,
        )
    )

    disclosure_indicators = (
        "reviewer relationships with industry",
        "financial benefit",
        "ownership/ partnership",
        "speakers bureau",
        "reviewer representation",
        "principal employ",
        "committee member",
    )

    return (
        has_appendix_heading
        and any(
            indicator in normalized
            for indicator in disclosure_indicators
        )
    )


# ============================================================
# Page-Aware Medical Content Classification
# ============================================================

def classify_medical_chunks(
    chunks: list[dict],
) -> list[dict]:
    """
    Classify medical chunks using page-level context.

    Workflow:
        1. Classify each chunk individually.
        2. Group chunks by source and PDF page.
        3. Detect administrative disclosure pages.
        4. Refine bibliography classification.
        5. Preserve clinical recommendations and tables.

    Safety rules:
        - Never delete chunks.
        - Never modify original clinical text.
        - Preserve source and citation metadata.
        - Do not overwrite clearly recognized clinical
          recommendations or clinical tables.
        - Do not modify the input list in place.
    """

    results = []
    page_groups = {}

    # --------------------------------------------------------
    # Step 1: Initial classification
    # --------------------------------------------------------

    for index, chunk in enumerate(chunks):

        if not isinstance(chunk, dict):
            raise ValueError(
                "Chunk must be a dictionary"
            )

        content_type = classify_content(
            chunk.get("text")
        )

        results.append({
            **chunk,
            "content_type": content_type,
            "classification_method": "heuristic_v1",
        })

        # Group chunks using source identity and PDF page.
        source_key = chunk.get(
            "source_id",
            chunk.get("source"),
        )

        page_number = chunk.get("page")

        if (
            source_key is not None
            and page_number is not None
        ):
            key = (
                source_key,
                page_number,
            )

            page_groups.setdefault(
                key, []
            ).append(index)

    # --------------------------------------------------------
    # Step 2: Page-level classification refinement
    # --------------------------------------------------------

    for indices in page_groups.values():

        page_text = " ".join(
            results[index]["text"]
            for index in indices
        )

        types = [
            results[index]["content_type"]
            for index in indices
        ]

        # ----------------------------------------------------
        # Rule A: Preserve identified table of contents
        # ----------------------------------------------------

        if "table_of_contents" in types:
            continue

        # ----------------------------------------------------
        # Rule B: Detect administrative disclosure appendices
        # ----------------------------------------------------

        if is_administrative_disclosure(page_text):

            for index in indices:

                # Protect clinical recommendations and tables.
                if results[index]["content_type"] not in (
                    "clinical_recommendation",
                    "clinical_table",
                ):

                    results[index]["content_type"] = (
                        "administrative"
                    )

                    results[index]["classification_method"] = (
                        "page_context_v2"
                    )

            continue

        # ----------------------------------------------------
        # Rule C: Refine bibliography classification
        # ----------------------------------------------------

        bibliography_count = types.count(
            "bibliography"
        )

        has_protected_content = any(
            content_type in (
                "clinical_recommendation",
                "clinical_table",
            )
            for content_type in types
        )

        # Only refine pages that are predominantly
        # bibliography and have no protected clinical content.
        if (
            len(indices) >= 4
            and bibliography_count / len(indices) >= 0.75
            and not has_protected_content
        ):

            for index in indices:

                if results[index]["content_type"] == (
                    "clinical_discussion"
                ):

                    results[index]["content_type"] = (
                        "bibliography"
                    )

                    results[index]["classification_method"] = (
                        "page_context_v2"
                    )

    # --------------------------------------------------------
    # Step 3: Return classified chunks
    # --------------------------------------------------------

    return results