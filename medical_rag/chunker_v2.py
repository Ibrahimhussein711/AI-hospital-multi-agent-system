"""Structure-aware medical PDF chunking (v2.4).

Separate table-of-contents entries from genuine clinical sections,
while retaining bibliography, appendix, page and citation metadata.
Word-based chunk_size; this is not a model-token count.
"""

import re

SECTION_HEADING = re.compile(
    r"(?<![\w.])(?P<number>(?:[1-9]\d?\.){2,6})\s+(?=[A-Z])"
)
SENTENCE_SPLIT = re.compile(r"(?<=[.!?])\s+(?=[A-Z(])")
ABBREVIATION = re.compile(
    r"(?:\b(?:Dr|Mr|Mrs|Ms|Fig|No|e\.g|i\.e)\.|\b\d+(?:\.\d+)+\.)$",
    re.IGNORECASE,
)
REFERENCES_HEADING = re.compile(
    r"^[ \t\u200b\u200c\u200d\ufeff]*REFERENCES[ \t\u200b\u200c\u200d\ufeff]*$",
    re.IGNORECASE | re.MULTILINE,
)
APPENDIX_HEADING = re.compile(
    r"^[^\n]{0,85}?\bAppendix\s+[1-9]\d*\s*\.",
    re.IGNORECASE | re.MULTILINE,
)

# e.g. "4.1.1. Low-Risk ...\b����e392" or "6. ...e419".
TOC_PAGE_REFERENCE = re.compile(r"\be\d{3,4}\b", re.IGNORECASE)
TOC_PAGE_AT_END = re.compile(r"\be\d{3,4}\s*$", re.IGNORECASE)
TOC_LEADERS = re.compile(r"(?:[.\u2026\ufffd]{3,}|[\x07\x08][.\u2026\ufffd]{2,})")
TOC_LABEL_START = re.compile(
    r"^(?:\d+(?:\.\d+)*\.?\s+|Abstract\b|Preamble\b|References\b|Appendix\b|"
    r"Top\s+\d+\b|Evidence\s+Gaps\b)",
    re.IGNORECASE,
)
TOC_HEADER = re.compile(r"^(?:table\s+of\s+)?contents\s*:?$", re.IGNORECASE)

# A full contents section spans multiple extracted PDF blocks/pages.
# Recognize its start and a genuine clinical heading marking its end.
# The running TOC entry "Top 10 Take-Home Messages ... e368" is NOT this heading.
CONTENTS_START = re.compile(
    r"(?m)^[ \t\u200b\u200c\u200d\ufeff]*(?:TABLE[ \t]+OF[ \t]+)?CONTENTS\b",
    re.IGNORECASE,
)
TAKE_HOME_SECTION_START = re.compile(
    r"(?m)^[ \t]*(?:"
    r"TOP[ \t]+10[ \t]+TAKE[- \t]+HOME[ \t]+MESSAGES[ \t]+FOR[ \t]+THE\b"
    r"|Top[ \t]+10[ \t]+Take[- \t]+Home[ \t]+Messages[ \t]*$"
    r")",
)


def is_toc_line(line: str) -> bool:
    """Recognize printed contents entries; do not classify prose by page alone."""
    stripped = line.strip()
    if not stripped:
        return False
    if TOC_HEADER.fullmatch(stripped):
        return True
    if not TOC_PAGE_REFERENCE.search(stripped):
        return False
    if TOC_LEADERS.search(stripped):
        return True
    return bool(TOC_PAGE_AT_END.search(stripped) and TOC_LABEL_START.search(stripped))


def split_toc_regions(text: str) -> list[tuple[str, str]]:
    """Split mixed TOC/clinical pages without discarding clinical text.

    Look ahead for a wrapped TOC title on the preceding line, too.
    PDF page numbers (2, 3, etc.) are never used as a shortcut.
    """
    pieces: list[tuple[str, str]] = []
    lines = text.splitlines(keepends=True)
    toc_line = [is_toc_line(line) for line in lines]

    # TOC entries often wrap their title across two lines before the
    # dot leaders and journal page number, e.g. "... e392".
    for index, line in enumerate(lines):
        candidate = line.strip()
        if (
            toc_line[index]
            or len(candidate) > 125
            or not TOC_LABEL_START.match(candidate)
        ):
            continue
        following = next(
            (j for j in range(index + 1, min(index + 3, len(lines)))
             if lines[j].strip()),
            None,
        )
        if following is not None and toc_line[following]:
            toc_line[index] = True

    current_region: str | None = None
    buffer: list[str] = []

    for line, is_contents in zip(lines, toc_line):
        if not line.strip():
            buffer.append(line)
            continue
        region = "table_of_contents" if is_contents else "main_text"
        if current_region is not None and current_region != region:
            previous = "".join(buffer)
            if previous.strip():
                pieces.append((current_region, previous))
            buffer = []
        current_region = region
        buffer.append(line)

    remainder = "".join(buffer)
    if remainder.strip():
        pieces.append((current_region or "main_text", remainder))
    return pieces



def split_toc_regions_with_state(
    text: str, in_contents: bool
) -> tuple[list[tuple[str, str]], bool]:
    """Protect the entire TOC span, including wrapped titles and page headers.

    State is carried across PDF pages. After the actual take-home messages
    heading, clinical prose remains searchable with section context reset.
    Standalone TOC entries (without CONTENTS) use the legacy line detector.
    """
    pieces: list[tuple[str, str]] = []

    if not in_contents:
        contents = CONTENTS_START.search(text)
        if contents is None:
            return split_toc_regions(text), False
        if text[:contents.start()].strip():
            pieces.append(("main_text", text[:contents.start()]))
        text = text[contents.start():]

    end = TAKE_HOME_SECTION_START.search(text)
    if end is None:
        if text.strip():
            pieces.append(("table_of_contents", text))
        return pieces, True

    if text[:end.start()].strip():
        pieces.append(("table_of_contents", text[:end.start()]))
    if text[end.start():].strip():
        pieces.append(("main_text", text[end.start():]))
    return pieces, False


def extract_section_title(text: str, heading_end: int) -> str:
    remaining = text[heading_end:]
    first_line = next((line.strip() for line in remaining.splitlines() if line.strip()), "")
    first_line = re.split(
        r"\b(?:COR\s+LOE|Recommendations?\s+for|CLINICAL\s+STATEMENTS)\b",
        first_line,
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    return " ".join(first_line.split()[:14]).strip(" .:;-")


def split_into_sections(
    text: str,
    current_section_id: str | None = None,
    current_section_title: str | None = None,
):
    boundaries = [(0, current_section_id, current_section_title)]
    for match in SECTION_HEADING.finditer(text):
        section_id = match.group("number").rstrip(".")
        section_title = extract_section_title(text, match.end())
        boundary = (match.start(), section_id, section_title)
        if match.start() == 0:
            boundaries[0] = boundary
        else:
            boundaries.append(boundary)

    for index, (start, section_id, section_title) in enumerate(boundaries):
        end = boundaries[index + 1][0] if index + 1 < len(boundaries) else len(text)
        section_text = text[start:end].strip()
        if section_text:
            yield section_text, section_id, section_title


def split_into_sentences(paragraph: str) -> list[str]:
    sentences: list[str] = []
    for part in SENTENCE_SPLIT.split(paragraph):
        if sentences and ABBREVIATION.search(sentences[-1]):
            sentences[-1] += " " + part
        else:
            sentences.append(part)
    return sentences


def build_text_units(section_text: str, max_words: int):
    paragraphs = re.split(r"\n\s*\n+", section_text)
    for paragraph in paragraphs:
        paragraph = " ".join(paragraph.split())
        if not paragraph:
            continue
        candidates = (
            [paragraph]
            if len(paragraph.split()) <= max_words
            else split_into_sentences(paragraph)
        )
        for candidate in candidates:
            words = candidate.split()
            for start in range(0, len(words), max_words):
                yield " ".join(words[start:start + max_words])


def split_page_regions(
    text: str, active_region: str
) -> tuple[list[tuple[str, str]], str]:
    """Preserve clinical, references and appendix text across page boundaries."""
    if active_region == "bibliography":
        appendix_match = APPENDIX_HEADING.search(text)
        if appendix_match:
            pieces = [
                ("bibliography", text[:appendix_match.start()]),
                ("appendix", text[appendix_match.start():]),
            ]
            return [(region, part) for region, part in pieces if part.strip()], "appendix"
        return [("bibliography", text)], "bibliography"

    if active_region == "appendix":
        return [("appendix", text)], "appendix"

    match = REFERENCES_HEADING.search(text)
    if match:
        pieces = [
            ("main_text", text[:match.start()]),
            ("bibliography", text[match.start():]),
        ]
        return [(region, part) for region, part in pieces if part.strip()], "bibliography"

    return [("main_text", text)], "main_text"


def chunk_pages_v2(
    pages: list[dict],
    chunk_size: int = 220,
    overlap: int = 30,
) -> list[dict]:
    """Return section-aware chunks, explicitly marking TOC and bibliography."""
    if type(chunk_size) is not int or chunk_size <= 0:
        raise ValueError("chunk_size must be a positive integer")
    if type(overlap) is not int or not 0 <= overlap < chunk_size:
        raise ValueError("overlap must be an integer between 0 and chunk_size")

    chunks: list[dict] = []
    previous_source = None
    current_section_id = None
    current_section_title = None
    current_region = "main_text"
    in_contents = False

    for page in pages:
        if not isinstance(page, dict) or not isinstance(page.get("text"), str):
            raise ValueError("Each page must contain text")
        if "source" not in page or "page" not in page:
            raise ValueError("Page metadata must include source and page")

        if page["source"] != previous_source:
            previous_source = page["source"]
            current_section_id = None
            current_section_title = None
            current_region = "main_text"
            in_contents = False

        page_chunk_index = 0
        region_pieces, current_region = split_page_regions(page["text"], current_region)

        for region, region_text in region_pieces:
            # A page can contain TOC lines and clinical lines.
            if region == "main_text":
                subregions, in_contents = split_toc_regions_with_state(
                    region_text, in_contents
                )
            else:
                in_contents = False
                subregions = [(region, region_text)]

            for subregion, subtext in subregions:
                if subregion == "main_text":
                    sections = split_into_sections(
                        subtext, current_section_id, current_section_title
                    )
                else:
                    # Do not let TOC, bibliography or appendix headings
                    # masquerade as clinical section IDs on later lines/pages.
                    current_section_id = None
                    current_section_title = None
                    sections = [(subtext, None, None)]

                for section_text, section_id, section_title in sections:
                    current_section_id = section_id
                    current_section_title = section_title

                    normalized = " ".join(section_text.split())
                    expected_heading = (
                        f"{section_id}. {section_title}"
                        if section_id and section_title else None
                    )
                    if expected_heading and normalized == expected_heading:
                        continue

                    buffer: list[str] = []
                    buffer_words = 0

                    def emit(text_units: list[str]):
                        nonlocal page_chunk_index
                        if not text_units:
                            return
                        chunks.append({
                            **{k: v for k, v in page.items() if k != "text"},
                            "text": " ".join(text_units),
                            "chunk_index": page_chunk_index,
                            "section_id": section_id,
                            "section_title": section_title,
                            "document_region": subregion,
                            "chunking_version": "v2_section_aware",
                            "chunking_revision": "v2.4_toc_boundaries",
                        })
                        page_chunk_index += 1

                    for unit in build_text_units(section_text, chunk_size):
                        count = len(unit.split())
                        if buffer and buffer_words + count > chunk_size:
                            emit(buffer)
                            overlap_units: list[str] = []
                            overlap_words = 0
                            for previous in reversed(buffer):
                                previous_count = len(previous.split())
                                if overlap_words + previous_count > overlap:
                                    break
                                if overlap_words + previous_count + count > chunk_size:
                                    break
                                overlap_units.insert(0, previous)
                                overlap_words += previous_count
                            buffer = overlap_units
                            buffer_words = overlap_words

                        buffer.append(unit)
                        buffer_words += count
                    emit(buffer)

    return chunks
