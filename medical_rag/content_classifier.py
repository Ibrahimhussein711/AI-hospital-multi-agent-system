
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

TOC_PAGE_REFERENCE = re.compile(
    r"\be\d{3,4}\b",
    re.IGNORECASE,
)


# ============================================================
# Individual Content Classification
# ============================================================

def classify_content(text: str) -> ContentType:
    """
    Classify medical text using content-based heuristics.

    Document region metadata is handled separately by
    classify_medical_chunks().
    """

    if not isinstance(text, str) or not text.strip():
        raise ValueError(
            "Content must be non-empty text"
        )

    normalized = " ".join(text.split())

    # --------------------------------------------------------
    # Rule 1: Table of Contents
    # --------------------------------------------------------

    if CONTENTS_PATTERN.search(normalized[:250]):
        return "table_of_contents"

    # --------------------------------------------------------
    # Rule 2: Bibliography
    # --------------------------------------------------------

    numbered_refs = NUMBERED_REFERENCE.findall(
        normalized
    )

    journal_refs = JOURNAL_CITATION.findall(
        normalized
    )

    if (
        len(numbered_refs) >= 2
        and len(journal_refs) >= 1
    ) or (
        REFERENCE_HEADING.search(normalized[:150])
        and len(journal_refs) >= 1
    ):
        return "bibliography"

    # --------------------------------------------------------
    # Rule 3: Clinical Tables
    # --------------------------------------------------------

    if TABLE_PATTERN.search(normalized[:250]):
        return "clinical_table"

    # --------------------------------------------------------
    # Rule 4: Clinical Recommendations
    # --------------------------------------------------------

    if RECOMMENDATION_PATTERN.search(normalized):
        return "clinical_recommendation"

    # --------------------------------------------------------
    # Rule 5: Conservative Fallback
    # --------------------------------------------------------

    return "clinical_discussion"


# ============================================================
# Administrative Disclosure Detection
# ============================================================

def is_administrative_disclosure(text: str) -> bool:
    """
    Detect administrative disclosure appendices.

    Require both:
        - An appendix heading.
        - An administrative disclosure indicator.

    Do not assume every appendix is non-clinical.
    """

    normalized = " ".join(
        text.casefold().split()
    )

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
# Page-Aware + Region-Aware Medical Classification
# ============================================================

def classify_medical_chunks(
    chunks: list[dict],
) -> list[dict]:
    """
    Classify medical chunks using:
        - Content-based heuristics.
        - Explicit document region metadata.
        - Page-level context.

    Supported document regions:
        - main_text
        - table_of_contents
        - bibliography
        - appendix

    Classification priorities:
        1. Explicit table_of_contents region.
        2. Explicit bibliography region.
        3. Content-based classification.
        4. Page-context refinement.

    Safety:
        - Never delete chunks.
        - Never modify original source text.
        - Never mutate input dictionaries.
        - Preserve source and citation metadata.
        - Never promote explicit TOC or bibliography
          regions to clinical evidence.
        - Do not automatically exclude appendices.
    """

    results = []
    page_groups = {}

    # ========================================================
    # Step 1: Classify Individual Chunks
    # ========================================================

    for index, chunk in enumerate(chunks):

        if not isinstance(chunk, dict):
            raise ValueError(
                "Chunk must be a dictionary"
            )

        text = chunk.get("text")

        # Validate text and calculate heuristic type.
        heuristic_type = classify_content(text)

        # Region metadata comes from Chunker v2.
        document_region = chunk.get(
            "document_region"
        )

        # ----------------------------------------------------
        # Priority 1: Explicit Table of Contents
        # ----------------------------------------------------

        if document_region == "table_of_contents":

            content_type = "table_of_contents"

            classification_method = (
                "document_region_v2"
            )

        # ----------------------------------------------------
        # Priority 2: Explicit Bibliography
        # ----------------------------------------------------

        elif document_region == "bibliography":


            content_type = "bibliography"

            classification_method = (
                "document_region_v2"
            )

        # ----------------------------------------------------
        # Priority 3: Content-Based Classification
        # ----------------------------------------------------

        else:

            content_type = heuristic_type

            classification_method = (
                "heuristic_v1"
            )

        # Preserve all original metadata.
        results.append({
            **chunk,
            "content_type": content_type,
            "classification_method": (
                classification_method
            ),
        })

        # ----------------------------------------------------
        # Protect non-clinical document regions
        # ----------------------------------------------------

        # TOC and bibliography are authoritative regions.
        # Do not refine them using page context.
        if document_region in (
            "table_of_contents",
            "bibliography",
        ):
            continue

        source_key = chunk.get("source_id")

        if source_key is None:
            source_key = chunk.get("source")

        page_number = chunk.get("page")

        if (
            source_key is not None
            and page_number is not None
        ):

            # Keep different regions separate,
            # even when they appear on the same page.
            group_key = (
                source_key,
                page_number,
                document_region,
            )

            page_groups.setdefault(
                group_key,
                [],
            ).append(index)

    # ========================================================
    # Step 2: Page-Context Refinement
    # ========================================================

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
        # Rule A: Continued Table of Contents
        # ----------------------------------------------------

        if "table_of_contents" in types:

            for index in indices:

                # Preserve protected clinical content.
                if (
                    results[index]["content_type"]
                    != "clinical_discussion"
                ):
                    continue

                text = results[index]["text"]

                toc_page_refs = (
                    TOC_PAGE_REFERENCE.findall(text)
                )

                if len(toc_page_refs) >= 2:

                    results[index]["content_type"] = (
                        "table_of_contents"
                    )

                    results[index]["classification_method"] = (
                        "page_context_v2"
                    )

            continue

        # ----------------------------------------------------
        # Rule B: Administrative Disclosure Appendices
        # ----------------------------------------------------

        if is_administrative_disclosure(page_text):

            for index in indices:

                # Do not override protected content.
                if results[index]["content_type"] not in (
                    "clinical_recommendation",
                    "clinical_table",
                    "bibliography",
                    "table_of_contents",
                ):

                    results[index]["content_type"] = (
                        "administrative"
                    )

                    results[index]["classification_method"] = (
                        "page_context_v2"
                    )

            continue

        # ----------------------------------------------------
        # Rule C: Bibliography-Dominant Pages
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

        # Only use majority classification when
        # a page contains enough evidence.
        if (
            len(indices) >= 4
            and bibliography_count / len(indices) >= 0.75
            and not has_protected_content
        ):

            for index in indices:

                if (
                    results[index]["content_type"]
                    == "clinical_discussion"
                ):

                    results[index]["content_type"] = (
                        "bibliography"
                    )

                    results[index]["classification_method"] = (
                        "page_context_v2"
                    )

    # ========================================================
    # Step 3: Return Classified Medical Chunks
    # ========================================================

    return results
