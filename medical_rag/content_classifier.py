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

# Printed journal page references used in
# table-of-contents entries, e.g. e368, e387.
TOC_PAGE_REFERENCE = re.compile(
    r"\be\d{3,4}\b",
    re.IGNORECASE,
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

    Administrative sections and continued table-of-contents
    chunks are refined later using page-level context.

    Never remove medical evidence based only on
    heuristic classification.
    """

    if not isinstance(text, str) or not text.strip():
        raise ValueError(
            "Content must be non-empty text"
        )

    normalized = " ".join(text.split())

    # --------------------------------------------------------
    # Rule 1: Detect structured table of contents
    # --------------------------------------------------------

    if CONTENTS_PATTERN.search(normalized[:250]):
        return "table_of_contents"

    # --------------------------------------------------------
    # Rule 2: Detect bibliography entries
    # --------------------------------------------------------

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

    # --------------------------------------------------------
    # Rule 3: Detect clinical tables
    # --------------------------------------------------------

    if TABLE_PATTERN.search(normalized[:250]):
        return "clinical_table"

    # --------------------------------------------------------
    # Rule 4: Detect clinical recommendations
    # --------------------------------------------------------

    if RECOMMENDATION_PATTERN.search(normalized):
        return "clinical_recommendation"

    # --------------------------------------------------------
    # Rule 5: Conservative fallback
    # --------------------------------------------------------

    return "clinical_discussion"


# ============================================================
# Administrative Disclosure Detection
# ============================================================

def is_administrative_disclosure(text: str) -> bool:
    """
    Identify administrative disclosure appendices.

    Require both:
        1. An appendix heading.
        2. An administrative disclosure indicator.

    Do not classify an appendix as administrative
    simply because it contains the word "Appendix".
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
        1. Classify individual chunks.
        2. Group chunks by source and PDF page.
        3. Detect continued table-of-contents chunks.
        4. Detect administrative disclosure appendices.
        5. Refine bibliography classifications.
        6. Preserve clinical citation metadata.

    Safety:
        - Never delete chunks.
        - Never modify original medical text.
        - Preserve source metadata and page numbers.
        - Protect clearly identified clinical tables
          and recommendations.
        - Do not mutate the original input chunks.
    """

    results = []
    page_groups = {}

    # --------------------------------------------------------
    # Step 1: Initial chunk classification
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

        # Group by source and PDF page.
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
    # Step 2: Refine classifications using page context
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
        # Rule A: Detect continued Table of Contents
        # ----------------------------------------------------

        if "table_of_contents" in types:

            for index in indices:

                # Never override clinical recommendations
                # or clinical tables.
                if results[index]["content_type"] != (
                    "clinical_discussion"
                ):
                    continue

                text = results[index]["text"]

                # Detect journal page references
                # such as e368, e387, e405.
                toc_page_refs = TOC_PAGE_REFERENCE.findall(
                    text
                )

                # Require multiple page references to avoid
                # classifying normal clinical text as contents.
                if len(toc_page_refs) >= 2:

                    results[index]["content_type"] = (
                        "table_of_contents"
                    )

                    results[index]["classification_method"] = (
                        "page_context_v2"
                    )

            continue

        # ----------------------------------------------------
        # Rule B: Detect administrative appendices
        # ----------------------------------------------------

        if is_administrative_disclosure(page_text):

            for index in indices:

                # Protect clearly recognized medical content.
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

        # Only refine predominantly bibliographic pages
        # that contain no clearly identified clinical
        # recommendations or tables.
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
    # Step 3: Return classified medical chunks
    # --------------------------------------------------------

    return results